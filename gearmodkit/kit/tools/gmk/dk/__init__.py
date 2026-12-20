"""gmk.dk — Modular DK package (split from dkcmd.py)."""
from gmk.dk.common import (
    DK_TAU, S_ok, per_auto, thd_pct, _pot_skew, _merge_cfgs_set,
    _config_cpp_literal, pot_group, encode_config, sync_runtime_header,
)
from gmk.dk.setup import dk_setup, dk_sweep
from gmk.dk.emit import dk_emit, _emit_tables, with_tables_apply
from gmk.dk.bridge import bridge_controls, dk_bridge
from gmk.dk.partition import dk_partition
from gmk.dk.cli import cmd_dk, dk_nl, dk_verify_cpp

__all__ = [
    'DK_TAU', 'S_ok', 'per_auto', 'thd_pct', '_pot_skew', '_merge_cfgs_set',
    '_config_cpp_literal', 'pot_group', 'encode_config', 'sync_runtime_header',
    'dk_setup', 'dk_sweep', 'dk_emit', '_emit_tables', 'with_tables_apply',
    'bridge_controls', 'dk_bridge', 'dk_partition', 'cmd_dk', 'dk_nl', 'dk_verify_cpp',
]
