-- Headless LuaJIT exporter for PathOfBuilding-PoE2 live data tables.
-- Usage:
--   cd vendor/PathOfBuilding-PoE2/src && \
--   LUA_PATH="../runtime/lua/?.lua;../runtime/lua/?/init.lua;./?.lua;./?/init.lua;;" \
--   luajit ../../../craft2exile/ingest/export_pob_data.lua <output_json_path>

local out_path = arg[1]
if not out_path or out_path == "" then
  io.stderr:write("Usage: luajit export_pob_data.lua <output_json_path>\n")
  os.exit(1)
end

dofile("../../../craft2exile/pob/bootstrap.lua")
local dkjson = require("dkjson")

local function sanitize(v, depth)
  depth = depth or 0
  if depth > 6 then return nil end
  local t = type(v)
  if t == "string" or t == "boolean" then
    return v
  elseif t == "number" then
    if v ~= v or v == math.huge or v == -math.huge then
      return nil
    end
    return v
  elseif t == "table" then
    local out = {}
    local is_array = true
    local max_idx = 0
    local count = 0
    for k, _ in pairs(v) do
      count = count + 1
      if type(k) == "number" and k >= 1 and math.floor(k) == k then
        if k > max_idx then max_idx = k end
      else
        is_array = false
      end
    end
    if is_array and count > 0 and max_idx == count then
      for i = 1, count do
        local sv = sanitize(v[i], depth + 1)
        if sv ~= nil then
          out[#out + 1] = sv
        end
      end
    else
      for k, val in pairs(v) do
        if type(k) == "string" or type(k) == "number" then
          local sv = sanitize(val, depth + 1)
          if sv ~= nil then
            out[tostring(k)] = sv
          end
        end
      end
    end
    return out
  end
  return nil
end

local function bool_tags_to_list(tags)
  local list = {}
  if type(tags) == "table" then
    for k, v in pairs(tags) do
      if v == true then
        list[#list + 1] = tostring(k)
      end
    end
    table.sort(list)
  end
  return list
end

local function collect_stat_lines(tbl)
  local lines = {}
  if type(tbl) == "table" then
    local i = 1
    while type(tbl[i]) == "string" do
      lines[#lines + 1] = tbl[i]
      i = i + 1
    end
  end
  return lines
end

-- 1. Base items
local item_bases = {}
for name, base in pairs(data.itemBases or {}) do
  if type(base) == "table" then
    local req = type(base.req) == "table" and base.req or {}
    item_bases[#item_bases + 1] = {
      name = tostring(name),
      item_type = tostring(base.type or ""),
      sub_type = tostring(base.subType or ""),
      req_level = tonumber(req.level) or 0,
      req_str = tonumber(req.str) or 0,
      req_dex = tonumber(req.dex) or 0,
      req_int = tonumber(req.int) or 0,
      tags = bool_tags_to_list(base.tags),
      implicit = type(base.implicit) == "string" and base.implicit or "",
      socket_limit = tonumber(base.socketLimit) or 0,
      raw = sanitize({
        type = base.type,
        subType = base.subType,
        quality = base.quality,
        socketLimit = base.socketLimit,
        implicit = base.implicit,
        req = base.req,
        tags = base.tags,
        weapon = base.weapon,
        armour = base.armour,
        flask = base.flask,
        charm = base.charm,
        hidden = base.hidden,
      }, 0),
    }
  end
end

-- 2. Uniques
local uniques = {}
for cat, list in pairs(data.uniques or {}) do
  if type(list) == "table" then
    for idx, entry in pairs(list) do
      if type(entry) == "string" and #entry > 0 then
        uniques[#uniques + 1] = {
          category = tostring(cat),
          index = tostring(idx),
          raw_text = entry,
        }
      end
    end
  end
end

-- 3. Item mods (standard, exclusive, corrupted, desecrated, jewel, flask, charm, incursion, runes/soul cores)
local mods = {}
local standard_mod_tables = {
  { family = "Item", tbl = data.itemMods and data.itemMods.Item },
  { family = "Exclusive", tbl = data.itemMods and data.itemMods.Exclusive },
  { family = "Corruption", tbl = data.itemMods and data.itemMods.Corruption },
  { family = "Desecrated", tbl = data.itemMods and data.itemMods.Desecrated },
  { family = "Jewel", tbl = data.itemMods and data.itemMods.Jewel },
  { family = "Flask", tbl = data.itemMods and data.itemMods.Flask },
  { family = "Charm", tbl = data.itemMods and data.itemMods.Charm },
  { family = "IncursionLimb", tbl = data.itemMods and data.itemMods.IncursionLimb },
}

for _, spec in ipairs(standard_mod_tables) do
  local tbl = spec.tbl
  if type(tbl) == "table" then
    for mod_id, m in pairs(tbl) do
      if type(m) == "table" then
        local stat_lines = collect_stat_lines(m)
        local mod_type = tostring(m.type or "")
        if spec.family == "Corruption" and mod_type == "" then
          mod_type = "Corrupted"
        end
        mods[#mods + 1] = {
          id = tostring(mod_id),
          mod_type = mod_type,
          affix = tostring(m.affix or ""),
          mod_group = tostring(m.group or ""),
          mod_family = spec.family,
          req_level = tonumber(m.level) or 0,
          stat_lines = stat_lines,
          weight_keys = sanitize(m.weightKey, 0) or {},
          weight_vals = sanitize(m.weightVal, 0) or {},
          tags = sanitize(m.modTags, 0) or {},
        }
      end
    end
  end
end

-- Runes / Soul Cores
if data.itemMods and type(data.itemMods.Runes) == "table" then
  for rune_name, slot_map in pairs(data.itemMods.Runes) do
    if type(slot_map) == "table" then
      for slot_name, entry in pairs(slot_map) do
        if type(entry) == "table" then
          local stat_lines = collect_stat_lines(entry)
          local rtype = tostring(entry.type or "Rune")
          local tags = {}
          if entry.canSocketInUniqueItems then tags[#tags + 1] = "can_socket_unique" end
          if entry.canSocketInJewellery then tags[#tags + 1] = "can_socket_jewellery" end
          if entry.canSocketInCorruptedSanctified then tags[#tags + 1] = "can_socket_corrupted" end
          if entry.localMod then tags[#tags + 1] = "local_mod" end
          mods[#mods + 1] = {
            id = "Rune:" .. tostring(rune_name) .. ":" .. tostring(slot_name),
            mod_type = rtype,
            affix = tostring(slot_name),
            mod_group = tostring(rune_name),
            mod_family = "Runes",
            req_level = tonumber(entry.levelReq) or 0,
            stat_lines = stat_lines,
            weight_keys = { tostring(slot_name) },
            weight_vals = { 1 },
            tags = tags,
          }
        end
      end
    end
  end
end

-- 4. Gems (enriched with data.skills)
local gems = {}
for gem_id, g in pairs(data.gems or {}) do
  if type(g) == "table" then
    local sk = (g.grantedEffectId and data.skills and data.skills[g.grantedEffectId]) or g.grantedEffect
    local tags_list = bool_tags_to_list(g.tags)
    local is_support = (g.tags and g.tags.support == true) or (sk and sk.support == true) or (g.gemType == "Support")
    local is_lineage = (g.tags and g.tags.lineage == true) or (sk and sk.isLineage == true) or (g.isLineage == true)

    local spirit_cost = 0
    local spirit_pct = 0
    if type(sk) == "table" and type(sk.levels) == "table" then
      local lvl1 = sk.levels[1]
      if type(lvl1) == "table" then
        spirit_cost = tonumber(lvl1.spiritReservationFlat) or 0
        spirit_pct = tonumber(lvl1.spiritReservationPercent) or 0
      end
    end

    local is_spirit = (not is_support) and (
      spirit_cost > 0
      or spirit_pct > 0
      or (g.tags and (g.tags.persistent == true or g.tags.buff == true or g.tags.meta == true or g.tags.spirit == true))
      or g.gemType == "Buff"
      or g.gemType == "Meta"
    )

    local kind = "skill"
    if is_lineage then
      kind = "lineage_support"
    elseif is_support then
      kind = "support"
    elseif is_spirit then
      kind = "spirit"
    end

    local weapon_types = {}
    if type(g.weaponRequirements) == "string" and #g.weaponRequirements > 0 then
      for w in g.weaponRequirements:gmatch("[^,]+") do
        local trimmed = w:match("^%s*(.-)%s*$")
        if #trimmed > 0 then
          weapon_types[#weapon_types + 1] = trimmed
        end
      end
    end

    gems[#gems + 1] = {
      id = tostring(g.id or gem_id),
      game_id = tostring(g.gameId or gem_id),
      name = tostring(g.name or ""),
      base_type_name = tostring(g.baseTypeName or g.name or ""),
      variant_id = tostring(g.variantId or ""),
      granted_effect_id = tostring(g.grantedEffectId or ""),
      gem_type = tostring(g.gemType or ""),
      kind = kind,
      req_str = tonumber(g.reqStr) or 0,
      req_dex = tonumber(g.reqDex) or 0,
      req_int = tonumber(g.reqInt) or 0,
      spirit_cost = spirit_cost,
      spirit_pct = spirit_pct,
      is_lineage = is_lineage and 1 or 0,
      tier = tonumber(g.Tier) or 0,
      natural_max_level = tonumber(g.naturalMaxLevel) or 20,
      weapon_types = weapon_types,
      tags = tags_list,
      tag_string = tostring(g.tagString or ""),
      description = (type(sk) == "table" and type(sk.description) == "string") and sk.description or "",
      gem_family = sanitize(g.gemFamily or (type(sk) == "table" and sk.gemFamily or nil), 0),
    }
  end
end

-- 5. Passive tree (latestTreeVersion, e.g. 0_5)
local tv = latestTreeVersion or "0_5"
local tree = main and main.tree and main.tree[tv]
local classes = {}
local ascendancies = {}
local passive_nodes = {}
local passive_edges = {}

if type(tree) == "table" then
  for idx, cls in pairs(tree.classes or {}) do
    if type(cls) == "table" and cls.name then
      local cid = tonumber(cls.integerId) or tonumber(idx) or 0
      classes[#classes + 1] = {
        id = cid,
        name = tostring(cls.name),
        start_node_id = tonumber(cls.startNodeId) or 0,
        base_str = tonumber(cls.base_str) or 0,
        base_dex = tonumber(cls.base_dex) or 0,
        base_int = tonumber(cls.base_int) or 0,
      }
      if type(cls.ascendancies) == "table" then
        for asc_idx, asc in pairs(cls.ascendancies) do
          if type(asc) == "table" and asc.name and asc.name ~= "None" then
            ascendancies[#ascendancies + 1] = {
              id = tostring(asc.internalId or asc.id or (cls.name .. "_" .. tostring(asc_idx))),
              class_id = cid,
              class_name = tostring(cls.name),
              name = tostring(asc.name),
              start_node_id = tonumber(asc.startNodeId) or 0,
            }
          end
        end
      end
    end
  end

  local edge_seen = {}
  for nid, node in pairs(tree.nodes or {}) do
    local num_id = tonumber(node.id) or tonumber(nid)
    if num_id and type(node) == "table" then
      local node_type = tostring(node.type or "Normal")
      local asc_name = type(node.ascendancyName) == "string" and node.ascendancyName or ""
      -- PoE 2 weapon set points can allocate main-tree Normal/Notable/Attribute nodes,
      -- but not Keystones, Jewel Sockets, ClassStart, Mastery, or Ascendancy nodes.
      local is_ws_eligible = 0
      if asc_name == "" and (node_type == "Normal" or node_type == "Notable") and not node.isKeystone and not node.isJewelSocket and not node.classStartIndex then
        is_ws_eligible = 1
      end
      local stats = {}
      if type(node.sd) == "table" then
        for _, line in ipairs(node.sd) do
          if type(line) == "string" then
            stats[#stats + 1] = line
          end
        end
      end
      passive_nodes[#passive_nodes + 1] = {
        id = num_id,
        name = tostring(node.dn or ""),
        node_type = node_type,
        ascendancy_name = asc_name,
        is_weapon_set_eligible = is_ws_eligible,
        stats = stats,
        raw = {
          id = num_id,
          dn = node.dn,
          type = node_type,
          ascendancyName = asc_name ~= "" and asc_name or nil,
          isAscendancyStart = node.isAscendancyStart or false,
          isKeystone = node.isKeystone or false,
          isNotable = node.isNotable or false,
          isJewelSocket = node.isJewelSocket or false,
          isAttribute = node.isAttribute or false,
          isSwitchable = node.isSwitchable or false,
          classStartIndex = node.classStartIndex,
          x = node.x,
          y = node.y,
        },
      }
      if type(node.linkedId) == "table" then
        for _, neighbor in ipairs(node.linkedId) do
          local nb = tonumber(neighbor)
          if nb and nb ~= num_id then
            local a, b = num_id, nb
            if a > b then a, b = b, a end
            local key = tostring(a) .. ":" .. tostring(b)
            if not edge_seen[key] then
              edge_seen[key] = true
              passive_edges[#passive_edges + 1] = { a, b }
            end
          end
        end
      end
    end
  end
end

-- 6. Crafting tables: essences, verisium_crafts, liquid_emotions, desecration_mods
local essences = {}
for eid, e in pairs(data.essences or {}) do
  if type(e) == "table" then
    local name = tostring(e.name or "")
    local tier_kind = "Normal"
    if tostring(eid):find("CorruptedEssence") then
      tier_kind = "Corrupted"
    elseif tostring(eid):find("PerfectEssence") or name:match("^Perfect ") then
      tier_kind = "Perfect"
    elseif tostring(eid):find("GreaterEssence") or name:match("^Greater ") then
      tier_kind = "Greater"
    elseif tostring(eid):find("LesserEssence") or name:match("^Lesser ") then
      tier_kind = "Lesser"
    end
    essences[#essences + 1] = {
      id = tostring(eid),
      name = name,
      essence_type = tostring(e.type or ""),
      tier_kind = tier_kind,
      tier_level = tonumber(e.tierLevel) or 0,
      mods_by_slot = sanitize(e.mods, 0) or {},
    }
  end
end

local verisium_crafts = {}
for base_name, entries in pairs(data.runeforgingCrafts or {}) do
  if type(entries) == "table" then
    for _, entry in ipairs(entries) do
      if type(entry) == "table" and entry.baseTypeId then
        verisium_crafts[#verisium_crafts + 1] = {
          base_name = tostring(base_name),
          target_id = tostring(entry.baseTypeId),
          result_name = tostring(entry.name or ""),
        }
      end
    end
  end
end

local liquid_emotions = {}
for em_id, em in pairs(data.emotions or {}) do
  if type(em) == "table" then
    liquid_emotions[#liquid_emotions + 1] = {
      id = tostring(em_id),
      name = tostring(em.name or ""),
      radius_jewel = em.radiusJewel and 1 or 0,
      tier_level = tonumber(em.tierLevel) or 0,
      mods = sanitize(em.mods, 0) or {},
    }
  end
end

local desecration_mods = {}
if data.itemMods and type(data.itemMods.Desecrated) == "table" then
  for mod_id, m in pairs(data.itemMods.Desecrated) do
    if type(m) == "table" then
      desecration_mods[#desecration_mods + 1] = {
        id = tostring(mod_id),
        mod_group = tostring(m.group or ""),
        req_level = tonumber(m.level) or 0,
        stat_lines = collect_stat_lines(m),
        weight_keys = sanitize(m.weightKey, 0) or {},
        weight_vals = sanitize(m.weightVal, 0) or {},
        tags = sanitize(m.modTags, 0) or {},
      }
    end
  end
end

local payload = {
  meta = {
    tree_version = tv,
    live_target_version = tostring(liveTargetVersion or ""),
    tree_version_list = sanitize(treeVersionList, 0) or {},
  },
  item_bases = item_bases,
  uniques = uniques,
  mods = mods,
  gems = gems,
  classes = classes,
  ascendancies = ascendancies,
  passive_nodes = passive_nodes,
  passive_edges = passive_edges,
  essences = essences,
  verisium_crafts = verisium_crafts,
  liquid_emotions = liquid_emotions,
  desecration_mods = desecration_mods,
}

local encoded, err = dkjson.encode(payload)
if not encoded then
  io.stderr:write("JSON encode error: " .. tostring(err) .. "\n")
  os.exit(2)
end

local f, ferr = io.open(out_path, "wb")
if not f then
  io.stderr:write("Failed to open output file " .. out_path .. ": " .. tostring(ferr) .. "\n")
  os.exit(3)
end
f:write(encoded)
f:close()

print(string.format(
  "Exported PoB2 %s: bases=%d uniques=%d mods=%d gems=%d classes=%d ascendancies=%d nodes=%d edges=%d essences=%d verisium=%d emotions=%d desecration=%d -> %s",
  tv, #item_bases, #uniques, #mods, #gems, #classes, #ascendancies, #passive_nodes, #passive_edges,
  #essences, #verisium_crafts, #liquid_emotions, #desecration_mods, out_path
))
