-- Fixed Studio-side SDK binding; user data is passed through a quoted JSON prelude.
local http = game:GetService("HttpService")
local world = game:GetService("Workspace")
local function crop(text, cap)
    local last = utf8.offset(text, cap + 1)
    return if last then string.sub(text, 1, last - 1) else text
end

-- ASCII case folding, Unicode code points for ?, no pattern-engine backtracking.
local function points(text)
    local result = {}
    for _, point in utf8.codes(string.lower(text)) do
        table.insert(result, point)
    end
    return result
end

local function glob(text, pattern)
    local chars = points(text)
    local index, token, lastStar, restart = 1, 1, nil, nil
    while index <= #chars do
        if pattern[token] ~= 42 and (pattern[token] == 63 or pattern[token] == chars[index]) then
            index += 1
            token += 1
        elseif pattern[token] == 42 then
            lastStar, restart = token, index
            token += 1
        elseif lastStar then
            restart += 1
            index, token = restart, lastStar + 1
        else
            return false
        end
    end
    while pattern[token] == 42 do
        token += 1
    end
    return token > #pattern
end

local function run()
    if args.marker and world:GetAttribute("BiomeProject") ~= args.marker then
        error("BiomeProject marker does not match the selected place", 0)
    end
    if game:GetService("RunService"):IsRunning() then
        error("Edit mode required", 0)
    end
    if args.operation == "probe" then
        return { place = crop(game.Name, 128), place_id = game.PlaceId }
    end
    if args.operation == "snapshot" then
        local http2 = game:GetService("HttpService")
        local cs = game:GetService("CollectionService")
        local allowlist = args.allowlist or {}
        local includeSource = args.include_source
        local pageIdx = args.page or 0
        local PAGE_LIMIT = 55000

        -- Typed value serializer
        local function typedValue(val)
            local t = typeof(val)
            if t == "CFrame" then
                local rx, ry, rz = val:ToEulerAnglesXYZ()
                return {_t="CFrame",
                    p={val.X, val.Y, val.Z},
                    r={val.RightVector.X, val.RightVector.Y, val.RightVector.Z,
                       val.UpVector.X, val.UpVector.Y, val.UpVector.Z,
                       val.LookVector.X, val.LookVector.Y, val.LookVector.Z}}
            elseif t == "Color3" then
                return {val.R, val.G, val.B}
            elseif t == "Vector3" then
                return {val.X, val.Y, val.Z}
            elseif t == "Vector2" then
                return {val.X, val.Y}
            elseif t == "UDim2" then
                return {val.X.Scale, val.X.Offset, val.Y.Scale, val.Y.Offset}
            elseif t == "UDim" then
                return {val.Scale, val.Offset}
            elseif t == "EnumItem" then
                return tostring(val)
            elseif t == "PhysicalProperties" then
                return {_t="PhysicalProperties", density=val.Density, friction=val.Friction,
                    elasticity=val.Elasticity, frictionWeight=val.FrictionWeight,
                    elasticityWeight=val.ElasticityWeight}
            elseif t == "BrickColor" then
                return {_t="BrickColor", n=tostring(val)}
            elseif t == "NumberRange" then
                return {_t="NumberRange", min=val.Min, max=val.Max}
            elseif t == "boolean" or t == "number" or t == "string" then
                return val
            elseif val == nil then
                return nil
            else
                return {_t="?", typeof=t}
            end
        end

        -- Stable path from DataModel root (e.g. "Workspace/Folder/Part")
        local function getPath(inst)
            if inst == nil then return nil end
            local parts = {}
            local cur = inst
            while cur ~= nil and not cur:IsA("DataModel") do
                table.insert(parts, 1, cur.Name)
                cur = cur.Parent
            end
            return table.concat(parts, "/")
        end

        -- Determine roots to traverse
        local roots = {}
        if args.root and args.root ~= "" then
            local node = world
            for seg in string.gmatch(args.root, "[^/]+") do
                node = node:FindFirstChild(seg)
                if node == nil then
                    error("Root path segment not found: " .. tostring(seg), 0)
                end
            end
            table.insert(roots, node)
        else
            local svcNames = {"Workspace", "Lighting", "ServerScriptService",
                               "StarterGui", "ReplicatedStorage"}
            for _, name in ipairs(svcNames) do
                local ok, svc = pcall(function() return game:GetService(name) end)
                if ok and svc then
                    table.insert(roots, svc)
                end
            end
            local sp = pcall(function() return game:GetService("StarterPlayer") end)
            if sp then
                local starterPlayer = game:GetService("StarterPlayer")
                local sps = starterPlayer:FindFirstChild("StarterPlayerScripts")
                if sps then
                    table.insert(roots, sps)
                end
            end
        end

        -- DFS collect all instances
        local allItems = {}
        local function visit(node)
            local cls = node.ClassName
            local props = {}
            local classProps = allowlist[cls] or {}
            for _, propName in ipairs(classProps) do
                if propName == "Source" and not includeSource then
                    -- omit script source when disabled
                elseif propName == "Attachment0" or propName == "Attachment1" then
                    -- instance references → stable path
                    local ok2, ref = pcall(function() return node[propName] end)
                    if ok2 and ref ~= nil then
                        props[propName] = getPath(ref)
                    end
                elseif propName == "PrimaryPart" then
                    local ok2, ref = pcall(function() return node[propName] end)
                    if ok2 and ref ~= nil then
                        props[propName] = getPath(ref)
                    end
                else
                    local ok2, val = pcall(function() return node[propName] end)
                    if ok2 and val ~= nil then
                        props[propName] = typedValue(val)
                    end
                end
            end
            -- Attributes: serialize all with typed values
            local rawAttrs = node:GetAttributes()
            local attrs = {}
            for k, v in pairs(rawAttrs) do
                attrs[k] = typedValue(v)
            end
            -- Tags
            local tags = cs:GetTags(node)
            table.insert(allItems, {
                path = getPath(node),
                class = cls,
                name = crop(node.Name, 128),
                props = props,
                attributes = attrs,
                tags = tags,
            })
            for _, child in ipairs(node:GetChildren()) do
                visit(child)
            end
        end
        for _, root in ipairs(roots) do
            visit(root)
        end

        -- Paginate by encoded size
        local pages = {}
        local page, pageChars = {}, 2
        for _, item in ipairs(allItems) do
            local encoded = http2:JSONEncode(item)
            if pageChars + #encoded + 2 > PAGE_LIMIT and #page > 0 then
                table.insert(pages, page)
                page, pageChars = {}, 2
            end
            table.insert(page, item)
            pageChars = pageChars + #encoded + 2
        end
        table.insert(pages, page)

        local numPages = #pages
        if pageIdx < 0 or pageIdx >= numPages then
            error("page out of range (0.." .. tostring(numPages - 1) .. ")", 0)
        end
        return {
            page = pageIdx,
            pages = numPages,
            done = pageIdx == numPages - 1,
            items = pages[pageIdx + 1],
        }
    end
    if args.operation == "tree" then
        local maxDepth = args.depth
        local maxNodes = args.max_nodes
        local rootNode = world
        if args.root and args.root ~= "" then
            for segment in string.gmatch(args.root, "[^/]+") do
                rootNode = rootNode:FindFirstChild(segment)
                if rootNode == nil then
                    error("Root path segment not found: " .. tostring(segment), 0)
                end
            end
        end
        local id = rootNode:GetAttribute("BiomeId")
        local rootRow = {
            name = crop(rootNode.Name, 128),
            class_name = rootNode.ClassName,
            biome_id = type(id) == "string" and #id > 0 and #id <= 128 and id or nil,
            children = {},
        }
        local count, truncated = 1, false
        local queue, head = {}, 1
        for _, child in rootNode:GetChildren() do
            table.insert(queue, {node = child, depth = 1, parent_row = rootRow})
        end
        while head <= #queue do
            if count >= maxNodes then truncated = true break end
            local entry = queue[head]; head += 1
            local node, depth, parentRow = entry.node, entry.depth, entry.parent_row
            local nid = node:GetAttribute("BiomeId")
            local row = {
                name = crop(node.Name, 128),
                class_name = node.ClassName,
                biome_id = type(nid) == "string" and #nid > 0 and #nid <= 128 and nid or nil,
                children = {},
            }
            table.insert(parentRow.children, row)
            count += 1
            if depth < maxDepth then
                for _, child in node:GetChildren() do
                    table.insert(queue, {node = child, depth = depth + 1, parent_row = row})
                end
            end
        end
        return {tree = rootRow, truncated = truncated}
    end
    local find = args.operation == "find"
    local pattern = if find then points(args.pattern) else nil
    local rows, target = {}, nil
    local seen, limited = 0, false
    local stack = {{items = world:GetChildren(), index = 1, depth = 1}}
    while #stack > 0 do
        local frame = stack[#stack]
        local node = frame.items[frame.index]
        if node == nil then
            table.remove(stack)
            continue
        end
        frame.index += 1
        seen += 1
        if seen > 10000 then
            limited = true
            break
        end
        local id = node:GetAttribute("BiomeId")
        if find then
            if glob(node.Name, pattern) then
                if #rows == args.limit then
                    limited = true
                    break
                end
                table.insert(rows, {
                    node_id = type(id) == "string" and #id > 0 and #id <= 128 and id or nil,
                    name = crop(node.Name, 128),
                    class_name = node.ClassName,
                })
            end
        elseif id == args.node_id then
            if target then
                error("BiomeId is ambiguous in Workspace", 0)
            end
            target = node
        end
        local children = node:GetChildren()
        if #children > 0 then
            if frame.depth == 32 then
                limited = true
            else
                table.insert(stack, {items = children, index = 1, depth = frame.depth + 1})
            end
        end
    end
    if find then
        return {nodes = rows, truncated = limited}
    end
    if limited then
        error("Workspace scan limit exceeded; cannot prove BiomeId is unique", 0)
    end
    if target == nil then
        error("No Workspace descendant has this BiomeId", 0)
    end
    if args.operation == "components" then
        local children = {}
        for _, child in target:GetChildren() do
            table.insert(children, {name = crop(child.Name, 128), class_name = child.ClassName})
        end
        local attributes = target:GetAttributes()
        local propsSummary = nil
        if target:IsA("BasePart") then
            local pos, sz = target.Position, target.Size
            propsSummary = {
                Position = {pos.X, pos.Y, pos.Z},
                Size = {sz.X, sz.Y, sz.Z},
                Anchored = target.Anchored,
                Transparency = target.Transparency,
            }
        end
        return {
            node_id = args.node_id,
            name = crop(target.Name, 128),
            class_name = target.ClassName,
            children = children,
            attributes = attributes,
            properties_summary = propsSummary,
        }
    end
    if args.kind ~= "string" and not target:IsA("BasePart") then
        error("This property requires a BasePart", 0)
    end
    if args.operation == "set" then
        local value = args.value
        if args.kind == "Vector3" or args.kind == "positive_vector3" then
            value = Vector3.new(value[1], value[2], value[3])
        end
        if target[args.property] ~= value then
            local history = game:GetService("ChangeHistoryService")
            if history:IsRecordingInProgress() then
                -- execute_luau already holds a recording; apply directly into it
                -- so the host's undo entry owns the change (GetCanUndo remains true).
                local ok, failure = pcall(function() target[args.property] = value end)
                if not ok then
                    error(failure, 0)
                end
            else
                local recording = history:TryBeginRecording("BiomeSetNodeProperty", "Biome Set " .. args.property)
                if not recording then
                    error("Could not start Studio undo recording; no change made", 0)
                end
                local ok, failure = pcall(function() target[args.property] = value end)
                history:FinishRecording(recording, if ok then Enum.FinishRecordingOperation.Commit
                    else Enum.FinishRecordingOperation.Cancel)
                if not ok then
                    error(failure, 0)
                end
            end
        end
    end
    local value = target[args.property]
    if typeof(value) == "Vector3" then
        value = {value.X, value.Y, value.Z}
    elseif type(value) == "string" then
        value = crop(value, 128)
    end
    return {node_id = args.node_id, property = args.property, value = value}
end
local ok, result = pcall(run)
local packet = if ok then {ok = true, data = result} else {ok = false, error = tostring(result)}
return "BIOME_STUDIO_RESULT=" .. http:JSONEncode(packet)
