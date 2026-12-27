import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import load_arm_args  # noqa: E402

WORD_STATE = {('PHY', 0x0026): 0x0092, ('PHY', 0x0020): 0}
WORD_LINES = ['chip_word phy_0026: equal', 'chip_word phy_0020: different']
CLEAR_STATE = {('PHY', 0x0460): 0, ('PHY', 0x0410): 0, **WORD_STATE}


def clear_lines(state):
    return load_arm_args.clear_lines(read=lambda kind, addr: state[kind, addr])


def test_chip_clear_passes_when_no_bit_is_set():
    assert clear_lines(CLEAR_STATE) == ['chip_clear phy_0460: pass', 'chip_clear phy_0410: pass']


def test_chip_clear_checks_all_16_bits_and_prints_no_value():
    for bit in range(16):
        assert clear_lines(CLEAR_STATE | {('PHY', 0x0460): 1 << bit}) == [
            'chip_clear phy_0460: fail', 'chip_clear phy_0410: pass']
        assert clear_lines(CLEAR_STATE | {('PHY', 0x0410): 1 << bit}) == [
            'chip_clear phy_0460: pass', 'chip_clear phy_0410: fail']


def test_chip_clear_without_a_read_is_not_a_fail_of_the_register():
    def read(kind, addr):
        raise OSError
    assert load_arm_args.clear_lines(read=read) == [
        'chip_clear phy_0460: note (no read)', 'chip_clear phy_0410: note (no read)']


def test_main_prints_the_clear_and_word_lines(tmp_path, monkeypatch, capsys):
    (tmp_path / 'mmio16write').write_text('')
    state = CLEAR_STATE | {('PHY', 0x0460): 1}
    monkeypatch.setattr(load_arm_args, 'chip_reader', lambda _dir: lambda kind, addr: state[kind, addr])
    assert load_arm_args.main(['--dfs-dir', str(tmp_path)]) == 0
    assert capsys.readouterr().out.splitlines() == [
        'chip_clear phy_0460: fail', 'chip_clear phy_0410: pass', *WORD_LINES]


def test_chip_word_compares_all_16_bits():
    words = {(kind, addr): word for _, kind, addr, word in load_arm_args.WORD_REGISTERS}
    assert load_arm_args.word_lines(read=lambda *key: words[key]) == [
        'chip_word phy_0026: equal', 'chip_word phy_0020: equal']
    for bit in range(16):
        assert load_arm_args.word_lines(read=lambda *key, flip=1 << bit: words[key] ^ flip) == [
            'chip_word phy_0026: different', 'chip_word phy_0020: different']


def test_chip_word_without_a_read_says_so():
    def read(kind, addr):
        raise OSError
    assert load_arm_args.word_lines(read=read) == [
        'chip_word phy_0026: note (no read)', 'chip_word phy_0020: note (no read)']


def test_chip_words_are_the_words_of_the_driver():
    source = (load_arm_args.HERE / '../../b43-next/phy_ac_rev18.c').read_text()
    for _, _, addr, word in load_arm_args.WORD_REGISTERS:
        assert source.count(f'b43_phy_write(dev, {addr:#06x}, {word:#06x});') == 1


def test_chip_reader_uses_debugfs_files(tmp_path):
    # A plain file gives back what was written last: here the data register address.
    (tmp_path / 'mmio16write').write_text('')
    (tmp_path / 'mmio16read').write_text('')
    read = load_arm_args.chip_reader(tmp_path)
    assert read('PHY', 0x1641) == 0x3fe
    assert (tmp_path / 'mmio16write').read_text() == '0x3fc 0x0 0x1641\n'
    assert read('RAD', 0x08ec) == 0x3da
    assert (tmp_path / 'mmio16write').read_text() == '0x3d8 0x0 0x08ec\n'


def test_main_without_debugfs_fails(tmp_path, capsys):
    assert load_arm_args.main(['--dfs-dir', str(tmp_path / 'none')]) == 1
    assert 'chip_' not in capsys.readouterr().out
