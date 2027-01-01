"""boat.lua, the game's own rule for a boat left behind (own.dropWhenLeft): the
game drops the anchors when its own player is more than 40 m away (bKillSwitch),
also while another player sails the boat. Off while another game moves it, on
again when this game takes it over or the owner's states stop, and not on for the
moment in which the boat goes from one player to the next."""
from test_boat_owner import KEY, SETUP

LEFT = SETUP + '''
function actor(switch)
    local a = { v = switch, writes = {} }
    return setmetatable({}, {
        __index = function(_, k) if k == "bKillSwitch" then return a.v end return a[k] end,
        __newindex = function(_, k, v)
            assert(k == "bKillSwitch", k)
            a.v = v
            a.writes[#a.writes + 1] = tostring(v)
        end })
end
own = upval(boat.tick, "own")
B = actor(true)
function left(driving) own.dropWhenLeft("id77", B, driving == true) end
function writes() return table.concat(B.writes, ",") end
'''


def _start(game, me=4, host=False):
    game.run(LEFT)
    game.run(f'start({me}, {"true" if host else "false"})')


def _state(game, slot, epoch):
    game.run(f'state({slot}, "{KEY}", {epoch})')


def test_off_while_another_player_sails(game):
    _start(game)
    _state(game, 2, 1)
    game.run('for i = 1, 50 do left() end')
    assert game.eval('B.bKillSwitch') is False
    assert game.eval('writes()') == "false"          # written once, not each tick


def test_also_at_the_host(game):
    _start(game, me=1, host=True)
    _state(game, 5, 1)
    game.run('left()')
    assert game.eval('B.bKillSwitch') is False


def test_on_again_at_the_wheel(game):
    _start(game)
    _state(game, 2, 1)
    game.run('left() left(true)')
    assert game.eval('writes()') == "false,true"


def test_on_again_when_the_states_stop(game):
    _start(game)
    _state(game, 2, 1)
    game.run('left()')
    # What tick does after a second without a state.
    game.run(f'upval(boat.handle, "remote")["{KEY}"] = nil own.quiet["{KEY}"] = 0.9 left()')
    assert game.eval('B.bKillSwitch') is False
    game.run(f'own.quiet["{KEY}"] = 1.1 left()')
    assert game.eval('B.bKillSwitch') is True


def test_not_on_between_two_players(game):
    # Player 2 sails, player 3 takes over: the kept state is player 2's and goes.
    _start(game)
    _state(game, 2, 1)
    game.run('left()')
    game.run(f'own.quiet["{KEY}"] = 0.5 claim(3, "{KEY}", 2)')
    assert game.eval(f'boat.controller("{KEY}")') == 3
    assert game.eval(f'upval(boat.handle, "remote")["{KEY}"]') is None
    game.run('left()')
    _state(game, 3, 2)
    game.run('left()')
    assert game.eval('writes()') == "false"


def test_the_game_that_moves_the_boat_keeps_the_rule(game):
    _start(game, me=1, host=True)
    game.run('left() left(true)')
    assert game.eval('writes()') == ""


def test_a_switch_already_off_is_left_alone(game):
    _start(game)
    game.run('B = actor(false)')
    _state(game, 2, 1)
    game.run('left() left(true)')
    assert game.eval('writes()') == ""


def test_a_new_world_forgets_it(game):
    _start(game)
    _state(game, 2, 1)
    game.run(f'left() boat.reset() B = actor(false) own.dropWhenLeft("{KEY}", B, true)')
    assert game.eval('writes()') == ""


TICK = LEFT + '''
local function named(s) return { ToString = function() return s end } end
SWITCH = {}
BOAT = setmetatable({}, {
    __index = function(_, k)
        if k == "bKillSwitch" then return SWITCH.v end
        if k == "AnchorsDropped" then return false end
        if k == "IsValid" then return function() return true end end
        if k == "GetAddress" then return function() return 77 end end
        if k == "GetFullName" then return function() return "BP_Boat_Barge_C /Game/Maps/W.W:L.Barge" end end
        if k == "GetFName" then return function() return named("Barge") end end
        if k == "GetClass" then return function() return { GetFName = function() return named("BP_Boat_Barge_C") end } end end
        if k == "GetComponentByClass" then
            return function() return { IsValid = function() return true end, PersistentUniqueId = 77 } end
        end
        if k == "K2_GetComponentsByClass" then return function() return {} end end
        if k == "K2_GetActorLocation" then return function() return { X = 9e5, Y = 9e5, Z = 0 } end end
        return nil
    end,
    __newindex = function(_, k, v) assert(k == "bKillSwitch", k) SWITCH.v = v SWITCH[#SWITCH + 1] = tostring(v) end })
SWITCH.v = true
function StaticFindObject() return nil end
function FindAllOf(n) return n == "VoyageBoatPawn" and { BOAT } or {} end
function FindObjects(_, n) return FindAllOf(n) end
-- Errors of what this stand-in boat cannot do (hull physics) are not the point.
function ticks(n) for _ = 1, n do clock = clock + 0.05 pcall(boat.tick) end end
'''


def _switch(game):
    return game.eval("SWITCH.v"), game.eval('table.concat(SWITCH, ",")')


def test_the_whole_tick_puts_it_off_and_on(game):
    game.run(TICK)
    game.run('start(4, false) ticks(1)')
    assert game.eval(f'boat.raw("{KEY}") == BOAT')
    for _ in range(20):
        _state(game, 2, 1)
        game.run('ticks(2)')
    assert _switch(game) == (False, "false")
    game.run(f'claim(4, "{KEY}", 2) ticks(1)')          # this game's own, a round up
    assert _switch(game) == (True, "false,true")