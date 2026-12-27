"""tcp_reduce of ap-station.sh (#233) keeps named TCP fields and no address."""
from __future__ import annotations

import subprocess
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "scripts/bcm43602/ap-station.sh"
SS = """0 0 192.0.2.10:40000 192.0.2.1:8000
\t skmem:(r0,rb131072,t1448,tb87040,f0,w2896,o0,bl0,d0) cubic wscale:8,8 rto:204 backoff:2 rtt:3.5/1.2 ato:40 mss:1448 cwnd:1 bytes_sent:1448 lastsnd:115 pacing_rate 12.3Mbps unacked:1 retrans:1/4
"""


def test_fields_stay_and_addresses_go() -> None:
    text = SCRIPT.read_text()
    body = text[text.index("tcp_reduce() {"):]
    body = body[:body.index("\n}\n") + 3]
    out = subprocess.run(["bash", "-c", body + "tcp_reduce 5.5"], input=SS, check=True, capture_output=True, text=True).stdout
    assert out == ("t=5.5 skmem:(r0,rb131072,t1448,tb87040,f0,w2896,o0,bl0,d0) rto:204 backoff:2 rtt:3.5/1.2 ato:40 cwnd:1 bytes_sent:1448 lastsnd:115"
                   " pacing_rate:12.3Mbps unacked:1 retrans:1/4\n")
