-- Headless LuaJIT bootstrap for unmodified PathOfBuilding-PoE2 checkout.
-- Handles SimpleGraphic/Pluto extensions (?. safe nav, +=/-= compound ops, bare continue)
-- in memory during loadfile/require without modifying any upstream PoB2 source file.

local orig_loadfile = loadfile
local orig_dofile = dofile

local function rewrite_continue(src)
  -- Only rewrite files that contain a bare `continue` statement (not `goto continue` or `::continue::`).
  local lines = {}
  for line in (src .. "\n"):gmatch("(.-)\n") do
    lines[#lines + 1] = line
  end
  local has_bare = false
  for _, l in ipairs(lines) do
    local code = l:gsub("%-%-.*$", "")
    if code:match("%f[%w_]continue%f[^%w_]") and not code:match("goto%s+continue") and not code:match("::continue::") then
      has_bare = true
      break
    end
  end
  if not has_bare then return src end

  -- Track nested block/loop indentation using standard Lua block tokens to inject ::__c2e_cont_N:: before the loop's `end`.
  local stack = {}
  local label_id = 0
  local pending_ends = {}
  for i, line in ipairs(lines) do
    local code = line:gsub("%-%-.*$", "")
    -- Strip quoted strings so keywords inside strings are ignored.
    local clean = code:gsub('"[^"\\]*"', '""'):gsub("'[^'\\]*'", "''")
    -- Count openers on this line in order
    local pos = 1
    while pos <= #clean do
      local s, e, tok = clean:find("%f[%w_]([%a_][%w_]*)%f[^%w_]", pos)
      if not s then break end
      pos = e + 1
      if tok == "for" or tok == "while" or tok == "repeat" then
        label_id = label_id + 1
        stack[#stack + 1] = { kind = "loop", label = "__c2e_cont_" .. label_id, used = false }
      elseif tok == "function" or tok == "if" then
        stack[#stack + 1] = { kind = "block" }
      elseif tok == "until" then
        for k = #stack, 1, -1 do
          if stack[k].kind == "loop" then
            if stack[k].used then
              pending_ends[i] = stack[k].label
            end
            table.remove(stack, k)
            break
          end
        end
      elseif tok == "end" then
        local top = stack[#stack]
        if top then
          if top.kind == "loop" and top.used then
            pending_ends[i] = top.label
          end
          stack[#stack] = nil
        end
      elseif tok == "continue" then
        -- Check it's not `goto continue` or `::continue::`
        local before = clean:sub(1, s - 1)
        if not before:match("goto%s*$") and not before:match("::%s*$") then
          for k = #stack, 1, -1 do
            if stack[k].kind == "loop" then
              stack[k].used = true
              lines[i] = lines[i]:gsub("%f[%w_]continue%f[^%w_]", "goto " .. stack[k].label, 1)
              break
            end
          end
        end
      end
    end
  end
  for idx, lbl in pairs(pending_ends) do
    lines[idx] = lines[idx]:gsub("(%f[%w_]end%f[^%w_])", "::" .. lbl .. ":: %1", 1)
  end
  return table.concat(lines, "\n")
end

local function desugar(src)
  -- Strip optional UTF-8 BOM and SimpleGraphic `#@` / `#!` line-1 header while keeping newline so line numbers match
  src = src:gsub("^\239\187\191", "")
  src = src:gsub("^#[^\r\n]*", "")
  -- Pluto arrow lambda: |args| -> expr
  src = src:gsub("|([^|\n]*)|%s*%->%s*([^\n}]+)", "function(%1) return %2 end")
  -- Safe navigation: ident?.[expr] -> (ident and ident[expr])
  src = src:gsub("([%a_][%w_%.]*)%?%.(%b[])", "(%1 and %1%2)")
  -- Safe navigation: ident?.field -> (ident and ident.field)
  src = src:gsub("([%a_][%w_%.]*)%?%.([%a_][%w_]*)", "(%1 and %1.%2)")
  local out = {}
  for line in (src .. "\n"):gmatch("(.-)\n") do
    -- Inline compound ops inside single-line `if ... then x += 1 elseif ... then x -= 1 end` or `for ... do x += 1 end`
    line = line:gsub("(%s+then%s+)([%a_][%w_%.%[%]\"']*)%s*%+=%s*([^;\n]-)(%s+elseif%s)", "%1%2 = %2 + (%3)%4")
    line = line:gsub("(%s+then%s+)([%a_][%w_%.%[%]\"']*)%s*%-=%s*([^;\n]-)(%s+end%f[%W])", "%1%2 = %2 - (%3)%4")
    line = line:gsub("(%s+do%s+)([%a_][%w_%.%[%]\"']*)%s*%+=%s*([^;\n]-)(%s+end%f[%W])", "%1%2 = %2 + (%3)%4")
    line = line:gsub("(%s+do%s+)([%a_][%w_%.%[%]\"']*)%s*%-=%s*([^;\n]-)(%s+end%f[%W])", "%1%2 = %2 - (%3)%4")
    -- Statement-level compound assignments (start of line only, never inside regex/string literals)
    line = line:gsub("^(%s*)([%a_][%w_%.%[%]\"']*)%s*%.%.=%s*([^\n]+)", "%1%2 = %2 .. (%3)")
    line = line:gsub("^(%s*)([%a_][%w_%.%[%]\"']*)%s*%*=%s*([^\n]+)", "%1%2 = %2 * (%3)")
    line = line:gsub("^(%s*)([%a_][%w_%.%[%]\"']*)%s*/=%s*([^\n]+)", "%1%2 = %2 / (%3)")
    line = line:gsub("^(%s*)([%a_][%w_%.%[%]\"']*)%s*%+=%s*([^\n]+)", "%1%2 = %2 + (%3)")
    line = line:gsub("^(%s*)([%a_][%w_%.%[%]\"']*)%s*%-=%s*([^\n]+)", "%1%2 = %2 - (%3)")
    out[#out + 1] = line
  end
  src = table.concat(out, "\n")
  src = rewrite_continue(src)
  return src
end

function loadfile(path, ...)
  local fn, err = orig_loadfile(path, ...)
  if fn or not path then return fn, err end
  local f = io.open(path, "r")
  if not f then return fn, err end
  local src = f:read("*a")
  f:close()
  if src:match("^\239?\187?\191?#") or src:find("%+=") or src:find("%-=") or src:find("%.%.=") or src:find("%*=") or src:find("/=") or src:find("%?%.") or src:find("continue") or src:find("|[^|\n]*|%s*%->") then
    return loadstring(desugar(src), "@" .. path)
  end
  return fn, err
end

function dofile(path)
  if not path then return orig_dofile() end
  local fn, err = loadfile(path)
  if not fn then error(err, 2) end
  return fn()
end

local orig_loader = package.loaders[2]
package.loaders[2] = function(modname)
  local ok, res = pcall(orig_loader, modname)
  if ok and type(res) == "function" then return res end
  local rel = modname:gsub("%.", "/")
  for tpl in package.path:gmatch("[^;]+") do
    local p = tpl:gsub("%?", rel)
    local f = io.open(p, "r")
    if f then
      f:close()
      local fn, err = loadfile(p)
      if fn then return fn end
      return "\n\tdesugar loader error (" .. p .. "): " .. tostring(err)
    end
  end
  if ok then return res end
  return "\n\t" .. tostring(res)
end

-- Pure-Lua utf8 compatibility shim when native lua-utf8 C module is unavailable
if not package.preload["lua-utf8"] then
  package.preload["lua-utf8"] = function()
    local m = {}
    for k, v in pairs(string) do m[k] = v end
    return m
  end
end

dofile("HeadlessWrapper.lua")
