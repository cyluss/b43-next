"""Tests of probe_read_effect.py with made-up registers."""
import pytest

import probe_read_effect as pre


class FakeChip:
    """Registers by behaviour: queue clears at a read, clock counts, word keeps its value, zero stays 0."""

    def __init__(self):
        self.time, self.up, self.reads = 0, True, 0
        self.queue_read_at = -1

    def check_up(self):
        if not self.up:
            raise pre.LinkDown

    def sleep(self, _):
        self.time += 100

    def read(self, space, *, addr):
        self.reads += 1
        if addr == 1:      # filled again before each pair, cleared by the first read
            self.queue_read_at += 1
            return 0x31 if self.queue_read_at % 2 == 0 else 0
        if addr == 2:      # changes only with time
            return 0x100 + self.time
        return {3: 0x55, 4: 0}.get(addr)


def classes(chip, addrs):
    return [row[1] for row in pre.probe(chip, registers=[('SHM', a) for a in addrs], sleep=chip.sleep)]


def test_each_behaviour_gets_its_class():
    assert classes(FakeChip(), [1, 2, 3, 4]) == ['clears', 'moves', 'stable', 'undecided']


def test_a_fast_counter_is_not_a_clear():
    near = [(n, n + 1) for n in range(1, 51)]
    assert pre.classify(near, near) == 'moves'


def test_reads_without_a_valid_pair_are_undecided():
    assert classes(FakeChip(), [9]) == ['undecided']


def test_probe_stops_when_the_interface_is_down():
    chip = FakeChip()
    chip.up = False
    with pytest.raises(pre.LinkDown):
        classes(chip, [3])
    assert chip.reads == 0


@pytest.mark.parametrize('addr', [0x0170, 0x0174, 0x0178, 0x017c, 0x0164])
def test_tx_status_queue_and_access_port_are_refused(addr, tmp_path):
    chip = pre.Chip(tmp_path, operstate=tmp_path / 'operstate')
    with pytest.raises(ValueError):
        chip.read('REG32', addr=addr)
    assert list(tmp_path.iterdir()) == []


def test_idle_registers_keeps_shared_memory_and_drops_the_ports():
    lines = ['  1.0 #1        cpu0 PHY.RD addr=0x0123 val=0x0001\n',
             '  1.0 #2        cpu0 PHY.RD addr=0x000f val=0x0001\n',
             '  1.0 #3        cpu0 OBJ.RD addr=0x0040 val=0x0001 sel=0x10000\n',
             '  1.0 #4        cpu0 OBJ.RD addr=0x0042 val=0x0001 sel=0x20000\n',
             '  1.0 #5        cpu0 REG.RD addr=0x0170 val=0x00000001\n',
             '  1.0 #6        cpu0 REG.RD addr=0x0180 val=0x00000001\n',
             '  1.0 #7        cpu0 PHY.WR addr=0x0222 val=0x0001\n']
    assert pre.idle_registers([lines]) == [('PHY', 0x0123), ('REG32', 0x0180), ('SHM', 0x0040)]
