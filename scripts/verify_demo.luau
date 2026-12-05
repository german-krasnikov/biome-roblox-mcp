-- In Studio's Command Bar, set expectedX to this run's fresh coordinate.
-- Run in Edit after reopening the saved place, and in Server during Play.
local expectedX = 12.375
local world = game:GetService("Workspace")
local found = {}
for _, node in world:GetChildren() do
    local id = node:GetAttribute("BiomeId")
    if id then
        assert(not found[id], "duplicate " .. id)
        found[id] = node
    end
end
assert(found.target and found.control, "wrong place")
assert(found.target.Position == Vector3.new(expectedX, 2, 0), "target coordinate is stale or wrong")
assert(found.control.Position == Vector3.new(5, 2, 0), "control instance changed")
if game:GetService("RunService"):IsRunning() then
    local score = world:WaitForChild("Score", 10)
    local coin = world:WaitForChild("Coin", 10)
    assert(score and coin and score.Value == 0, "playtest must start fresh")
    local player = assert(game:GetService("Players"):GetPlayers()[1], "Play must have one player")
    local character = player.Character or player.CharacterAdded:Wait()
    assert(character:WaitForChild("HumanoidRootPart", 10), "character did not load")
    character:PivotTo(coin.CFrame + Vector3.new(0, 5, 0))
    local untilTime = os.clock() + 5
    repeat task.wait() until score.Value ~= 0 or os.clock() >= untilTime
    assert(score.Value == 1 and not coin.CanTouch, "coin not collected exactly once")
    character:PivotTo(coin.CFrame + Vector3.new(0, 5, 0))
    task.wait(1.25)
    assert(score.Value == 1, "coin incremented twice")
    print("BIOME_DEMO_PLAY_OK")
else
    assert(world.Score.Value == 0, "play state leaked into Edit")
    print("BIOME_DEMO_EDIT_OK")
end
