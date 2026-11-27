import time

import raylib as rl
from colorama import Fore

import config
from board import Board
from cli import Arguments
from player import Player, Token


class Game:
    TOKEN_CREATE_COST: int = 10
    TOKEN_CREATE_MIN_ENERGY: int = 10
    TOKEN_SACRIFICE_GAIN: int = 10
    TOKEN_CAPTURE_GAIN: int = 7
    MOVE_COST: int = 0
    MAX_TOKENS_PER_PLAYER: int = 5
    NOTIF_DISPAY_TIME: float = 3

    def __init__(self, args: Arguments) -> None:
        self.players: list[Player] = [Player(i) for i in range(args.player_count)]
        self.board: Board = Board(args.seed)
        self.current_player_id: int = 0
        self.game_state: bool = False  # False: setup, True: play
        self.args = args
        self.round_count: int = 0
        self._is_running: bool = True
        self._start_time: float = time.time()

        self.game_notif: str | None = None
        self.notif_time: float = 0

        self.LAST_ROUND: int = self.args.player_count * config.MAX_ROUND
        self.selected_token: Token | None = None

        print("---")
        print(f"Board Seed  : {args.seed}")
        print(f"Player Count: {args.player_count}")
        print(f"Total Tokens: {args.player_token_count}")
        print("---")

    def is_running(self) -> bool:
        return not rl.WindowShouldClose() and self._is_running

    def quit(self) -> None:
        self._is_running = False
        total_time = time.time() - self._start_time
        print(f"Time Played: {total_time:.2f}s")

    def _notif_message(self, text: str):
        self.game_notif = text
        self.notif_time = self.NOTIF_DISPAY_TIME

    def _get_mouse_tile(self) -> tuple[int, int]:
        return (
            min(max(rl.GetMouseX() // config.CELL_SIZE, 0), config.BOARD_SIZE - 1),
            min(max(rl.GetMouseY() // config.CELL_SIZE, 0), config.BOARD_SIZE - 1),
        )

    def _is_occupied(self, x: int, y: int, ignore: Token | None = None) -> bool:
        for p in self.players:
            for t in p.tokens:
                if t is not ignore and (t.x, t.y) == (x, y):
                    return True
        return False

    def _setup_complete(self) -> bool:
        return all(len(p.tokens) >= self.args.player_token_count for p in self.players)

    def _take_colliding_token(self, x: int, y: int) -> Token | None:
        for i in range(self.args.player_count):
            if i == self.current_player_id:
                continue
            for t in self.players[i].tokens:
                if (t.x, t.y) == (x, y):
                    self.players[i].tokens.remove(t)
                    return t
        return None

    def setup_mode(self) -> None:
        if not rl.IsMouseButtonPressed(rl.MOUSE_BUTTON_LEFT):
            return

        player_id = -1
        if rl.IsKeyDown(rl.KEY_ONE):
            player_id = 0
        elif rl.IsKeyDown(rl.KEY_TWO):
            player_id = 1
        elif rl.IsKeyDown(rl.KEY_THREE) and self.args.player_count > 2:
            player_id = 2
        elif rl.IsKeyDown(rl.KEY_FOUR) and self.args.player_count > 3:
            player_id = 3
        else:
            return

        if len(self.players[player_id].tokens) >= self.args.player_token_count:
            return

        tile_x, tile_y = self._get_mouse_tile()
        if self._is_occupied(tile_x, tile_y):
            return

        token = Token(tile_x, tile_y)
        print(f"{Fore.MAGENTA}SETUP:{Fore.RESET} Player {player_id + 1} added {token}")
        self.players[player_id].tokens.append(token)

    def play_mode(self) -> None:
        player = self.players[self.current_player_id]
        tile_x, tile_y = self._get_mouse_tile()

        # create token
        if rl.IsKeyPressed(rl.KEY_Y):
            if (
                player.energy >= self.TOKEN_CREATE_MIN_ENERGY
                and len(player.tokens) < self.MAX_TOKENS_PER_PLAYER
                and not self._is_occupied(tile_x, tile_y)
            ):
                player.energy -= self.TOKEN_CREATE_COST
                player.tokens.append(Token(tile_x, tile_y))
                print(
                    f"{Fore.CYAN}PLAY:{Fore.RESET} Player {self.current_player_id + 1} spawned a token at ({tile_x}, {tile_y})"
                )
                print(f"-> Energy: {player.energy}")
                self._notif_message(
                    f"Player {player.id + 1}: -{self.TOKEN_CREATE_COST} energy"
                )
            return

        # sacrifice token
        if rl.IsKeyPressed(rl.KEY_T) and self.selected_token is not None:
            player.energy += self.TOKEN_SACRIFICE_GAIN
            player.tokens.remove(self.selected_token)
            print(
                f"{Fore.CYAN}PLAY:{Fore.RESET} Player {self.current_player_id + 1} sacrificed {self.selected_token}"
            )
            self.selected_token = None
            print(f"-> Energy: {player.energy}")
            self._notif_message(
                f"Player {player.id + 1}: +{self.TOKEN_SACRIFICE_GAIN} energy"
            )
            return

        if not rl.IsMouseButtonPressed(rl.MOUSE_BUTTON_LEFT):
            return

        # 1st click: select a token
        if self.selected_token is None:
            self.selected_token = player.get_selection(tile_x, tile_y)
            return

        # Click same tile again: deselect
        if (self.selected_token.x, self.selected_token.y) == (tile_x, tile_y):
            self.selected_token = None
            return

        # Moving costs energy
        if player.energy < self.MOVE_COST:
            return

        player.energy -= self.MOVE_COST

        captured = self._take_colliding_token(tile_x, tile_y)
        if captured:
            player.captured += 1
            player.energy += self.TOKEN_CAPTURE_GAIN
            print(
                f"{Fore.CYAN}PLAY:{Fore.RESET} Player {self.current_player_id + 1} captured {captured}"
            )

        print(
            f"{Fore.CYAN}PLAY:{Fore.RESET} Player {self.current_player_id + 1} moved {self.selected_token} -> ({tile_x}, {tile_y})"
        )
        self.selected_token.x = tile_x
        self.selected_token.y = tile_y
        self.selected_token = None

    def _setup_round(self) -> None:
        player = self.players[self.current_player_id]
        print(
            f"{Fore.CYAN}PLAY:{Fore.RESET} Round {self.round_count + 1}/{self.LAST_ROUND}"
        )
        print(f"{Fore.CYAN}PLAY:{Fore.RESET} Player {self.current_player_id + 1}")
        player.add_energy()
        player.consume_energy()
        print(f"-> Energy: {player.energy}")

    def _next_round(self) -> None:
        self.selected_token = None
        self.current_player_id = (self.current_player_id + 1) % self.args.player_count
        self.round_count += 1
        self._setup_round()

    def update(self) -> None:
        if self.notif_time > 0:
            self.notif_time -= rl.GetFrameTime()
        else:
            self.game_notif = None

        if not self.game_state:
            self.game_state = self._setup_complete()
            if self.game_state:
                self._start_time = time.time()
                self._setup_round()

        if self.game_state:
            self.play_mode()
        else:
            self.setup_mode()

        if rl.IsKeyPressed(rl.KEY_ENTER) and self.game_state:
            self._next_round()

        if self.round_count >= self.LAST_ROUND or rl.IsKeyPressed(rl.KEY_ESCAPE):
            self.quit()

    def draw(self) -> None:
        self.board.draw()

        if self.selected_token is not None:
            rl.DrawRectangleLinesEx(
                (
                    self.selected_token.x * config.CELL_SIZE,
                    self.selected_token.y * config.CELL_SIZE,
                    config.CELL_SIZE,
                    config.CELL_SIZE,
                ),
                8,
                config.PLAYER_COLOR[self.current_player_id],
            )

        for player in self.players:
            player.draw()

        if self.game_notif is not None:
            rl.DrawText(self.game_notif.encode(), 10, 10, 36, rl.BLACK)
