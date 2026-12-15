# Asahi Linux의 macOS 드라이버 역공학 방법

조사일 2026-12-12. 1차 출처(asahilinux.org, AsahiLinux GitHub 저장소)만 근거로 쓴다. 각 주장 끝에 출처 URL을 적는다. 출처에서 확인하지 못한 것은 "확인하지 못함"으로 적는다. 2차 출처(뉴스, 포럼)는 근거로 쓰지 않았다.

## 1. m1n1 hypervisor로 macOS 추적

- m1n1 hypervisor는 macOS를 거의 bare metal 그대로 실행하면서 하드웨어 접근을 "transparently intercepting and logging" 한다. 게스트는 실제 M1 하드웨어를 보고, 수정 없이 실행된다. 출처: https://asahilinux.org/2021/08/progress-report-august-2021/
- hypervisor의 일부는 Python으로 쓰였고, 별도 호스트의 Python 코드가 원격으로 제어한다. 실행을 멈추거나 단일 단계 실행을 할 수 있고, 게스트 실행 중에 tracer를 다시 올릴 수 있다. 출처: 같은 글.
- 장치 단위 tracer: 각 tracer는 특정 하드웨어의 동작을 안다(예: GPIO tracer는 핀 상태 변경을 보고한다). 출처: 같은 글.
- 코드 구조(m1n1 `proxyclient`):
  - `proxyclient/hv/`의 스크립트를 `run_guest.py -m`으로 올린다. 출처: https://github.com/AsahiLinux/m1n1/blob/main/proxyclient/hv/README.md
  - `trace_all.py`는 ADT(Apple device tree)의 `/arm-io` 전체 MMIO 범위를 `trace_range(..., mode=TraceMode.ASYNC)`로 추적하고, 시끄러운 장치를 `trace_device("/arm-io/aic", False)`처럼 끈다. 출처: https://github.com/AsahiLinux/m1n1/blob/main/proxyclient/hv/trace_all.py
  - 추적 모드는 `OFF`, `BYPASS`, `ASYNC`, `UNBUF`, `WSYNC`, `SYNC`, `HOOK`이다. 이벤트 하나는 flags(CPU, 폭, 쓰기 여부), `pc`, `addr`, `data`를 담는다. 출처: https://github.com/AsahiLinux/m1n1/blob/main/proxyclient/m1n1/hv/types.py
  - 기반 클래스 `Tracer`는 `trace_regmap()`으로 주소 범위에 레지스터 맵을 붙이고, 이벤트마다 `r_<레지스터>`/`w_<레지스터>` 이름의 처리 함수를 부른다. 모든 접근 값을 `RegCache`에 둔다. `HOOK` 모드는 접근을 가로채 대신 실행한다. `ADTDevTracer`는 ADT 경로의 `reg` 항목마다 레지스터 맵을 붙인다. 출처: https://github.com/AsahiLinux/m1n1/blob/main/proxyclient/m1n1/trace/__init__.py
  - `PrintTracer`는 로그 줄과 함께 `p.write32(base + off, val)` / `p.read32(...)` 형태의 Python 문장을 파일에 쓴다. 즉 추적 로그가 proxyclient에서 다시 실행할 수 있는 스크립트 형태다. 출처: 같은 파일.
- mailbox/RTKit: Apple 보조 프로세서(ASC)는 자체 펌웨어를 실행하고 mailbox로 주 CPU와 통신한다. ASC tracer는 메시지를 해석하고 RTKit syslog를 hypervisor 콘솔에 출력한다. DCP tracer는 메서드 호출용 공유 메모리 버퍼를 trace 파일로 내보내고, Python 디코더가 양방향 호출 기록으로 바꾼다. 출처: https://asahilinux.org/2021/08/progress-report-august-2021/
- Broadcom Wi-Fi(PCIe)도 tracer가 있다. `trace_wlan.py`는 PCIe config 공간(BAR0 window, backplane addr/data 레지스터), BAR0 window 해석으로 backplane 코어별(chipcommon, pcie2, 80211 등) 접근 분류, 공유 SRAM 구조와 ring 정보, 제어 ring 메시지(ioctl 요청/응답)를 기록한다. chipset 표에는 4388만 있다. 출처: https://github.com/AsahiLinux/m1n1/blob/main/proxyclient/hv/trace_wlan.py
- MMIO 트랩의 하드웨어 기전(stage 2 페이지 테이블 등)은 이번에 읽은 1차 출처에서 확인하지 못했다.

## 2. 커널 코드 전에 Python 시제품

- DCP: tracer 로그를 이해하려고 RPC 프로토콜과 마샬링을 Python으로 구현했고, 같은 코드로 Python 시제품 DCP 드라이버를 만들었다. 출처: https://asahilinux.org/2021/08/progress-report-august-2021/
- GPU: GPU tracer에 Python 구조체 정의를 채우던 개발자가 "flip it on its head" 해서, 같은 구조체 정의로 Python GPU 드라이버를 만들어 실기에서 빠르게 시험했다. 출처: https://asahilinux.org/2022/11/tales-of-the-m1-gpu/
- `proxyclient/experiments/`에 실기 실험 스크립트가 있다: `agx_1tri.py`, `agx_boot.py`, `dcp.py`, `speaker_amp.py`, `audio_capture.py`, `mmio_sweep.py`, `pcie_enable_devices.py` 등. 각 스크립트의 내용은 이번에 읽지 않았다. 출처: https://github.com/AsahiLinux/m1n1/tree/main/proxyclient/experiments
- 핵심 관찰: tracer와 시제품 드라이버가 같은 레지스터 맵과 구조체 정의를 쓴다(`m1n1.hw.*`, `m1n1.fw.*`). 예: `trace_codecs.py`는 `m1n1.hw.codecs`의 레지스터 맵으로 I2C 앰프(TAS5770, SN012776, CS42L84, SSM3515) 접근을 해석한다. 출처: https://github.com/AsahiLinux/m1n1/blob/main/proxyclient/hv/trace_codecs.py

## 3. Linux 이식과 검증

- GPU: Rust 커널 드라이버로 kmscube를 렌더링하고, GNOME 데스크톱과 게임(Xonotic)을 실행해 확인했다. 출처: https://asahilinux.org/2022/11/tales-of-the-m1-gpu/
- GPU 사용자 공간 드라이버: Khronos 적합성 시험을 통과해 결과를 Khronos에 냈다("tens of thousands of tests"). 출처: https://asahilinux.org/2023/08/first-conformant-m1-gpu-driver/
- 같은 글은 macOS 컴파일러가 쓰지 않는 명령을 실기에서 "guess-and-check"로 확인했다고 적는다. 즉 trace에 없는 동작은 실기 probe로 확인했다. 출처: 같은 글.
- 저작권 정책은 하드웨어를 직접 probe하는 방법을 먼저 들고, 그것으로 부족하면 macOS를 실행해 무엇을 하는지 본다고 적는다. 출처: https://asahilinux.org/copyright/
- 오디오: 스피커 안전 모델(speakersafetyd)은 2단계 열 모델로 voice coil 온도를 추정한다. 문서는 "Speaker safety models have yet to be fully validated on all models"라고 적는다. DSP 값을 어디서 얻었는지는 그 문서에 없다. 출처: https://asahilinux.org/docs/sw/audio-userspace/
- trace 동등성 주장: 읽은 1차 출처 어디에도 "Linux 드라이버의 trace가 macOS trace와 같다"는 주장이나, trace 비교를 합격 기준으로 쓴다는 문장이 없다. 검증은 기능 시험(앱, 데스크톱, 적합성 시험, 실기 probe)이다. 이것은 읽은 글(위 5개 URL과 m1n1 코드) 범위의 관찰이고, 다른 글에 그런 주장이 있는지는 확인하지 못했다.

## 4. 클린룸과 법적 규칙

출처는 모두 https://asahilinux.org/copyright/ 이다.

- 하드웨어 probe와 macOS 동작 관찰(tracing)이 기본 방법이다. "Register values and command buffers are usually not considered copyrightable."
- "Asahi Linux does not ban binary disassembly and decompilation as a means to obtain knowledge", 다만 "this is a dangerous road"라고 적는다.
- 사용자 공간 그래픽 드라이버 바이너리는 disassemble이나 decompile을 하지 않는다.
- 그 밖의 기여자는 "textbook clean-room approach"를 따른다. 바이너리를 분석한 사람은 하드웨어의 깨끗한 문서만으로 일한다.
- 공개되지 않은 저작물(유출된 소스나 바이너리 포함)은 쓰지 않는다. APSL로 공개된 Apple 코드는 동작 이해의 참고로만 보고 복사하지 않는다.
- 2021년 글은 macOS 드라이버를 disassemble하는 것이 저작권 지위를 위태롭게 할 수 있으므로, 대신 "record a log of the hardware accesses that the official drivers perform on a real system, without actually looking at the code"라고 적는다. 출처: https://asahilinux.org/2021/08/progress-report-august-2021/

## 5. 구체 사례

| 대상 | 추적한 것 | 시제품 | 검증 | 출처 |
|---|---|---|---|---|
| GPU(AGX) | ASC 펌웨어와의 공유 구조체, GPU tracer | Python 드라이버(tracer와 같은 구조체 정의), `experiments/agx_*.py` | kmscube, GNOME, 게임, 적합성 시험 | https://asahilinux.org/2022/11/tales-of-the-m1-gpu/ , https://asahilinux.org/2023/08/first-conformant-m1-gpu-driver/ |
| DCP 디스플레이 | mailbox와 공유 메모리 RPC 버퍼 | Python RPC 구현과 시제품 DCP 드라이버 | 출처에서 확인하지 못함 | https://asahilinux.org/2021/08/progress-report-august-2021/ |
| 오디오 앰프 | I2C 앰프 레지스터 접근(`trace_codecs.py`) | `experiments/speaker_amp.py`(내용 읽지 않음) | 안전 모델은 모든 기종에서 검증 전 | https://github.com/AsahiLinux/m1n1/blob/main/proxyclient/hv/trace_codecs.py , https://asahilinux.org/docs/sw/audio-userspace/ |
| Wi-Fi(Broadcom PCIe) | config 공간, BAR0 window 별 backplane 코어 접근, SRAM 공유 구조, ring ioctl | 출처에서 확인하지 못함 | 출처에서 확인하지 못함 | https://github.com/AsahiLinux/m1n1/blob/main/proxyclient/hv/trace_wlan.py |

## 6. 우리 방법과의 대응

| Asahi 단계 | 우리 단계 | 차이 |
|---|---|---|
| m1n1 hypervisor가 실기에서 macOS의 MMIO를 가로채 기록 | 같은 MacBook에서 QEMU+VFIO(x-no-mmap)로 macOS Recovery를 실행하고 `vfio_region_read/write`와 config trace로 BAR0·config 접근을 모두 기록 | 같은 형태(실기 카드, 가상화 계층에서 기록). Asahi는 이벤트에 `pc`, CPU를 함께 남긴다 |
| 장치별 tracer가 레지스터 맵으로 접근을 해석(`trace_wlan.py`는 BAR0 window와 backplane 코어 분류) | trace 후처리(코어별 분류는 우리 도구 기준) | Asahi는 tracer와 드라이버 시제품이 같은 레지스터 정의를 쓴다 |
| `PrintTracer`가 로그를 `p.write/p.read` 스크립트로 내보냄 | 해당 단계 없음 | Asahi 로그는 실기에서 바로 재실행 가능한 형태 |
| proxyclient Python 시제품으로 실기에서 하드웨어 동작 재현 | 단위 harness에서 macOS trace를 read oracle로 써서 AC-PHY bring-up 실행 | 우리 재현은 실기가 아니라 기록된 읽기 값 위에서 돈다 |
| trace 비교를 합격 기준으로 쓴다는 근거 없음 | `equiv.py`가 8개 init 단계에서 불변인 508개 레지스터의 최종 값과 table cell을 비교(순서는 비교 안 함) | 우리가 Asahi보다 형식적 비교를 더 한다. Asahi 출처에는 대응 단계 없음 |
| 기능 시험(앱, 데스크톱, 적합성 시험), 실기 guess-and-check probe | 공중 측정(throughput, association) | 기능 판정은 같은 방향. Asahi는 실기 probe를 명시적으로 쓴다 |
| 클린룸: 하드웨어 접근 기록과 probe가 기본, 바이너리 분석자는 문서만 넘김 | trace, readback, arm 실험만 근거(벤더 코드 디컴파일 없음) | 같은 원칙 |

## 7. 권고(recommendations)

아래는 조사에서 끌어낸 권고이고, Asahi가 직접 권한 것이 아니다.

1. 권고: trace를 실기 재실행 스크립트로 내보내는 단계를 둔다(Asahi `PrintTracer`의 `p.write/p.read` 형태에 대응). Linux에서 카드에 macOS의 쓰기 열을 그대로 재생하고, 같은 위치의 읽기 값을 macOS trace와 비교한다. 이것이 "실기가 macOS에서와 같이 응답하는가"를 보는 단계가 된다.
2. 권고: 우리 드라이버를 실기에서 돌리며 읽기 값을 기록하고(read oracle 없이), harness가 oracle로 준 값과 실기 값이 다른 주소를 목록으로 낸다. 차이가 나는 주소가 harness 판정을 믿을 수 없는 곳이다.
3. 권고: tracer, harness, 드라이버가 레지스터 이름과 비트 정의를 한 곳에서 공유한다(Asahi는 tracer와 시제품이 `m1n1.hw.*` 정의를 같이 쓴다). 해석 차이로 생기는 비교 오류를 줄인다.
4. 권고: `equiv.py` 통과를 동등성 주장으로 쓰지 않는다. Asahi 출처도 trace 동등성을 주장하지 않고 기능 시험으로 판정한다. 최종 판정은 공중 측정으로 두고, equiv는 회귀 검출 도구로 적는다.

## 사용한 출처

- https://asahilinux.org/2021/08/progress-report-august-2021/
- https://asahilinux.org/2022/11/tales-of-the-m1-gpu/
- https://asahilinux.org/2023/08/first-conformant-m1-gpu-driver/
- https://asahilinux.org/copyright/
- https://asahilinux.org/docs/sw/audio-userspace/
- https://github.com/AsahiLinux/m1n1/blob/main/proxyclient/hv/README.md
- https://github.com/AsahiLinux/m1n1/blob/main/proxyclient/hv/trace_all.py
- https://github.com/AsahiLinux/m1n1/blob/main/proxyclient/hv/trace_wlan.py
- https://github.com/AsahiLinux/m1n1/blob/main/proxyclient/hv/trace_codecs.py
- https://github.com/AsahiLinux/m1n1/blob/main/proxyclient/m1n1/trace/__init__.py
- https://github.com/AsahiLinux/m1n1/blob/main/proxyclient/m1n1/hv/types.py
- https://github.com/AsahiLinux/m1n1/tree/main/proxyclient/experiments
