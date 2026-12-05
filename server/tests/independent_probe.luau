-- Test-only observer/driver. No import of the adapter's scene traversal or property binding.
local world = game:GetService("Workspace")
assert(world:GetAttribute("BiomeProject") == args.marker, "wrong place")
local positions = {}
for _, node in world:GetChildren() do
    local id = node:GetAttribute("BiomeId")
    if id then
        assert(not positions[id], "duplicate fixture ID")
        positions[id] = {node.Position.X, node.Position.Y, node.Position.Z}
    end
end
local score = assert(world:FindFirstChild(args.score_name), "missing score")
local coin = assert(world:FindFirstChild(args.token_name), "missing token")
local running = game:GetService("RunService"):IsRunning()
local player = game:GetService("Players"):GetPlayers()[1]
local character = player and player.Character
local ready = character ~= nil and character:FindFirstChild("HumanoidRootPart") ~= nil
if args.touch then
    assert(running and ready, "Play character not ready")
    -- Let the normal Touched handler update the game state.
    character:PivotTo(coin.CFrame + Vector3.new(0, 5, 0))
end
return "BIOME_STUDIO_RESULT=" .. game:GetService("HttpService"):JSONEncode({
    ok = true,
    data = {positions = positions, score = score.Value, can_touch = coin.CanTouch,
        running = running, player_ready = ready, place_id = game.PlaceId},
})
