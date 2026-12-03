-- Craft2Exile persistent stdio JSON-RPC 2.0 daemon for PathOfBuilding-PoE2.
-- Launch from vendor/PathOfBuilding-PoE2/src with:
--   LUA_PATH="../runtime/lua/?.lua;../runtime/lua/?/init.lua;./?.lua;./?/init.lua;;" \
--     luajit ../../../craft2exile/pob/bridge.lua
--
-- Redirects all PoB2 startup and print/ConPrintf output to stderr so stdout
-- carries strictly one JSON-RPC 2.0 response object per line.

local real_stdout = io.stdout
local real_stderr = io.stderr

-- Redirect default output and print() to stderr before booting PoB2.
io.output(real_stderr)
print = function(...)
  local n = select("#", ...)
  local parts = {}
  for i = 1, n do
    parts[i] = tostring(select(i, ...))
  end
  real_stderr:write(table.concat(parts, "\t") .. "\n")
  real_stderr:flush()
end

dofile(os.getenv("CRAFT2EXILE_BOOTSTRAP_LUA") or "../../../craft2exile/pob/bootstrap.lua")
local dkjson = require("dkjson")

local function send_json(obj)
  local encoded = dkjson.encode(obj)
  real_stdout:write(encoded .. "\n")
  real_stdout:flush()
end

local function safe_num(v)
  if type(v) ~= "number" then
    return 0.0
  end
  if v ~= v or v == math.huge or v == -math.huge then
    return 0.0
  end
  return v
end

local STAT_KEYS = {
  "CombinedDPS",
  "FullDPS",
  "TotalDPS",
  "AverageDamage",
  "Speed",
  "CritChance",
  "CritMultiplier",
  "Life",
  "EnergyShield",
  "Mana",
  "Armour",
  "Evasion",
  "TotalEHP",
  "PhysicalMaximumHitTaken",
  "FireMaximumHitTaken",
  "ColdMaximumHitTaken",
  "LightningMaximumHitTaken",
  "ChaosMaximumHitTaken",
  "FireResist",
  "ColdResist",
  "LightningResist",
  "ChaosResist",
  "Str",
  "Dex",
  "Int",
  "ReqStr",
  "ReqDex",
  "ReqInt",
  "Spirit",
  "SpiritUnreserved",
  "LifeRegenRecovery",
  "ManaRegenRecovery",
}

local function primary_dps(stats)
  if stats.CombinedDPS and stats.CombinedDPS > 0 then
    return stats.CombinedDPS
  end
  if stats.FullDPS and stats.FullDPS > 0 then
    return stats.FullDPS
  end
  return stats.TotalDPS or 0.0
end

local function eval_xml_internal(xml, name, include_exported_xml)
  if type(xml) ~= "string" or #xml == 0 then
    return nil, "xml must be a non-empty string"
  end

  if GlobalCache and GlobalCache.cachedData then
    wipeGlobalCache()
  end
  __mainObject__.promptMsg = nil

  loadBuildFromXML(xml, name or "Craft2Exile")

  if __mainObject__.promptMsg then
    local msg = tostring(__mainObject__.promptMsg)
    __mainObject__.promptMsg = nil
    return nil, "PoB2 XML load error: " .. msg
  end

  build = __mainObject__.main.modes["BUILD"]
  if not build or not build.calcsTab then
    return nil, "PoB2 build mode failed to initialize"
  end

  build.calcsTab:BuildOutput()
  runCallback("OnFrame")

  if __mainObject__.promptMsg then
    local msg = tostring(__mainObject__.promptMsg)
    __mainObject__.promptMsg = nil
    return nil, "PoB2 calculation error: " .. msg
  end

  local out = build.calcsTab.mainOutput or {}
  local stats = {}
  for _, k in ipairs(STAT_KEYS) do
    stats[k] = safe_num(out[k])
  end

  local raw_stats = {}
  for k, v in pairs(out) do
    if type(k) == "string" and type(v) == "number" then
      if v == v and v ~= math.huge and v ~= -math.huge then
        raw_stats[k] = v
      end
    end
  end

  local allocated_nodes = 0
  if build.spec and build.spec.allocNodes then
    for _ in pairs(build.spec.allocNodes) do
      allocated_nodes = allocated_nodes + 1
    end
  end

  local points_used = 0
  if build.spec and build.spec.CountAllocNodes then
    local ok_cnt, used = pcall(function()
      return build.spec:CountAllocNodes()
    end)
    if ok_cnt and type(used) == "number" then
      points_used = used
    end
  end

  local unmet_requirements = {}
  if stats.ReqStr > stats.Str then
    table.insert(unmet_requirements, string.format("Unmet Strength requirement: %d / %d", stats.Str, stats.ReqStr))
  end
  if stats.ReqDex > stats.Dex then
    table.insert(unmet_requirements, string.format("Unmet Dexterity requirement: %d / %d", stats.Dex, stats.ReqDex))
  end
  if stats.ReqInt > stats.Int then
    table.insert(unmet_requirements, string.format("Unmet Intelligence requirement: %d / %d", stats.Int, stats.ReqInt))
  end
  if stats.SpiritUnreserved < 0 then
    table.insert(unmet_requirements, string.format("Negative unreserved Spirit: %.1f", stats.SpiritUnreserved))
  end
  if build.controls and build.controls.warnings and build.controls.warnings.lines then
    for _, line in ipairs(build.controls.warnings.lines) do
      if type(line) == "string" and #line > 0 then
        table.insert(unmet_requirements, line)
      end
    end
  end

  local exported_xml = nil
  if include_exported_xml ~= false then
    local ok_save, saved = pcall(function()
      return build:SaveDB("code")
    end)
    if ok_save and type(saved) == "string" then
      exported_xml = saved
    end
  end

  local result = {
    stats = stats,
    raw_stats = raw_stats,
    allocated_nodes = allocated_nodes,
    points_used = points_used,
    tree_version = (build.spec and build.spec.treeVersion) or latestTreeVersion,
    target_version = build.targetVersion or liveTargetVersion,
    unmet_requirements = unmet_requirements,
    exported_xml = exported_xml,
  }
  return result, nil
end

local function handle_request(req)
  local method = req.method
  local params = req.params or {}

  if method == "ping" then
    return {
      ready = true,
      targetVersion = liveTargetVersion,
      latestTreeVersion = latestTreeVersion,
    }, nil
  elseif method == "eval_xml" then
    return eval_xml_internal(params.xml, params.name, params.include_exported_xml)
  elseif method == "ablate_xml" then
    local base_res, base_err = eval_xml_internal(params.base_xml, params.name or "Base", false)
    if base_err then
      return nil, "base_xml evaluation failed: " .. tostring(base_err)
    end
    local base_stats = base_res.stats
    local base_dps = primary_dps(base_stats)
    local base_ehp = base_stats.TotalEHP or 0.0
    local base_life = base_stats.Life or 0.0
    local base_es = base_stats.EnergyShield or 0.0
    local base_spirit = base_stats.SpiritUnreserved or 0.0

    local variants = params.variants or {}
    local results = {}
    for _, v in ipairs(variants) do
      local var_res, var_err = eval_xml_internal(v.xml, v.id or "Variant", false)
      if var_err then
        table.insert(results, {
          id = v.id,
          target_type = v.target_type,
          target_name = v.target_name,
          error = var_err,
          dps_delta_pct = 0.0,
          ehp_delta_pct = 0.0,
          life_delta = 0.0,
          es_delta = 0.0,
          spirit_delta = 0.0,
        })
      else
        local vs = var_res.stats
        local var_dps = primary_dps(vs)
        local var_ehp = vs.TotalEHP or 0.0
        local dps_delta_pct = 0.0
        if base_dps > 0 then
          dps_delta_pct = ((var_dps - base_dps) / base_dps) * 100.0
        end
        local ehp_delta_pct = 0.0
        if base_ehp > 0 then
          ehp_delta_pct = ((var_ehp - base_ehp) / base_ehp) * 100.0
        end
        table.insert(results, {
          id = v.id,
          target_type = v.target_type,
          target_name = v.target_name,
          dps_delta_pct = safe_num(dps_delta_pct),
          ehp_delta_pct = safe_num(ehp_delta_pct),
          life_delta = safe_num((vs.Life or 0.0) - base_life),
          es_delta = safe_num((vs.EnergyShield or 0.0) - base_es),
          spirit_delta = safe_num((vs.SpiritUnreserved or 0.0) - base_spirit),
          base_dps = safe_num(base_dps),
          variant_dps = safe_num(var_dps),
          base_ehp = safe_num(base_ehp),
          variant_ehp = safe_num(var_ehp),
        })
      end
    end

    return {
      base = base_res,
      variants = results,
    }, nil
  else
    return nil, "Unknown JSON-RPC method: " .. tostring(method)
  end
end

-- Signal readiness on stderr only (stdout remains strictly JSON-RPC responses).
real_stderr:write("[bridge.lua] PoB2 LuaJIT JSON-RPC daemon ready (tree " .. tostring(latestTreeVersion) .. ")\n")
real_stderr:flush()

while true do
  local line = io.stdin:read("*l")
  if not line then
    break
  end
  if line:match("%S") then
    local req, _, decode_err = dkjson.decode(line)
    if not req or type(req) ~= "table" then
      send_json({
        jsonrpc = "2.0",
        id = dkjson.null,
        error = { code = -32700, message = "Parse error: " .. tostring(decode_err) },
      })
    else
      local req_id = req.id
      local ok, res, app_err = xpcall(function()
        return handle_request(req)
      end, debug.traceback)
      if not ok then
        send_json({
          jsonrpc = "2.0",
          id = req_id,
          error = { code = -32603, message = "Internal error: " .. tostring(res) },
        })
      elseif app_err then
        send_json({
          jsonrpc = "2.0",
          id = req_id,
          error = { code = -32000, message = tostring(app_err) },
        })
      else
        send_json({
          jsonrpc = "2.0",
          id = req_id,
          result = res,
        })
      end
    end
  end
end
