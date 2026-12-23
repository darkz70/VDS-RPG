"""Игровой движок. Снаружи используется как прежде: engine.<функция>."""
from .hero import _profile_view, new_player, add_character, player_max_hp, team_size, bonus_slots, char_base, char_stats, char_damage, suppress_mult, allocate_point, set_team
from .auto import _roll, battle
from .chapters import chapter_unlocked, unlocked_chapters
from .session import _battle_setup, _sess_public, start_battle, _sess_unit_ref, _sess_damage
from .turns import battle_turn, _apply_battle_win
from .rifts import rift_today, _rift_source_locations, _rift_pending_valid, start_rift_battle, _apply_rift_win
from .ranked import RANK_BOT_NAMES, rank_for_mmr, ranked_start, _apply_ranked_win, _apply_ranked_lose
from .roster import upgrade_cost, can_upgrade, upgrade_character, evolve_character, open_pack
from .items import start_brew, claim_brew, use_potion, gen_item, add_loot, equip, unequip
from .views import public_character, public_state
