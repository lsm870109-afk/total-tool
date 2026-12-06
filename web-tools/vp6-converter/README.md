# NBA Live 06 EA VP6 Converter

일반 영상 파일을 EA Multimedia 컨테이너(`.vp6`)로 변환하는 **로컬 PC용 웹 UI + 변환 서버**다. 기존 NBA06 도구와 독립된 폴더이며, 브라우저에서 파일을 선택하되 실제 인코딩은 사용자 PC에서 수행한다.

## 현재 구현 범위

- HTML UI: 영상 파일, 출력 FPS, VP6 버전, 양자화 값, 오디오 처리, 파일명 설정
- Python 로컬 서버: 업로드 파싱, FFprobe 검사, FFmpeg 전처리, NihAV 실행
- VP6 조건: 해상도를 16픽셀 매크로블록 배수로 패딩하고 YUV420 raw AVI 생성
- EA 출력: NihAV의 `--output-format ea` 경로 사용
- 출력 검사: 파일 선두의 `MVhd` EA 컨테이너 시그니처 확인 후에만 다운로드 허용
- 보안/안정성: 서버는 localhost(127.0.0.1)에만 바인딩, 파일 업로드 2GB 제한, 임시 폴더 자동 정리

## 준비물

1. Python 3.10 이상
2. FFmpeg 및 FFprobe를 설치하고 PATH에 등록
3. NihAV의 `nihav-encoder` 실행 파일

### NihAV 인코더 준비

NihAV 개발자는 안전 문제를 이유로 실행 바이너리를 직접 배포하지 않고 소스 빌드를 안내하고 있어.

1. [Rust 설치](https://www.rust-lang.org/tools/install) 후 터미널에서 `rustc --version`을 확인한다. 1.69 이상이어야 한다.
2. [NihAV 소스 번들](https://nihav.org/nihav.gitbundle)과 [nihav-encoder 소스 번들](https://nihav.org/nihav-encoder.gitbundle)을 내려받는다.
3. Git이 설치된 터미널에서 각 번들을 Git 저장소로 준비한다. 공식 안내의 저장소 배치 및 Cargo 경로 조건을 따른다.
4. `nihav-encoder` 소스 디렉터리에서 `cargo build --release`를 실행한다.
5. 빌드 결과 `nihav-encoder.exe`를 이 도구의 `tools` 폴더에 복사한다.

공식 빌드 안내: https://nihav.org/vp6enc.html

NihAV 개발자의 공개 EA 출력 예시는 아래와 같다.

```sh
nihav-encoder --input input.avi --output output.vp6 --output-format ea --ostream0 timebase=32767/983019,encoder=vp6,version=vp61,quant=60
```

공식 안내: https://nihav.org/vp6enc.html

NihAV 안내에는 EA 출력 명령이 제시되어 있지만, 원본 게임에서의 재생 호환성은 보장하지 않는다고 명시돼 있다. 이 프로젝트도 게임 호환성을 검증 완료했다고 주장하지 않는다.

## 설치 / 실행 (Windows)

1. FFmpeg를 설치하고 `ffmpeg -version`, `ffprobe -version` 명령이 실행되는지 확인한다.
2. NihAV에서 빌드한 `nihav-encoder.exe`를 이 폴더의 `tools` 폴더에 넣는다.
3. 또는 환경변수 `NIHAV_ENCODER`에 실행 파일 전체 경로를 지정한다.
4. `run.bat` 실행.
5. 브라우저에서 http://127.0.0.1:8765 접속.

NihAV 안내의 빌드 방식은 Rust 1.69 이상을 사용해 NihAV 저장소와 nihav-encoder 저장소를 준비한 뒤 `cargo build --release`를 실행하는 것이다. 원 프로젝트의 빌드 안내를 우선 확인한다.

## 오디오 주의

오디오 포함 모드는 첫 오디오 스트림을 PCM 16-bit / 44.1 kHz / stereo로 정규화해 AVI 중간 파일에 넣고, NihAV EA 출력기에 전달한다. 다만 EA muxer가 해당 오디오 스트림을 수용하고 NBA Live 06이 그 오디오 코덱/청크 구성을 읽는지는 별도 검증이 필요하다. 실패하면 오류 전문이 표시된다. 무음 출력은 UI에서 영상 전용 모드를 선택한다.

**중요:** EA 컨테이너는 영상 코덱만 맞는다고 게임에서 재생되는 게 아니다. 오디오 청크, 스트림 헤더, 프레임 타이밍, 파일 구조까지 영향을 줄 수 있다. 결과물의 `MVhd` 확인은 컨테이너 시작 시그니처 검사일 뿐 완전한 구조 검증이 아니다. 반드시 원본 백업 후 NBA Live 06에서 직접 테스트한다.

## 설정

- 기본 VP6 버전: VP6.1
- 기본 FPS: 30
- 기본 quant: 40 (0~63, NihAV 안내 기준 숫자가 클수록 품질 우선)
- 출력 크기: 원본 비율 유지 + 16픽셀 단위 패딩

## 문제 해결

- 서버 준비 상태가 빨간색이면 FFmpeg / FFprobe / NihAV 경로를 확인한다.
- NihAV가 EA muxer 또는 오디오 스트림 오류를 내면 오류 전문을 보관한다.
- 게임이 로딩 중 멈추거나 화면/소리가 깨지면 해당 파일을 반복 사용하지 말고 원본으로 롤백한다.
- 우선 영상 전용 파일로 컨테이너 재생 여부를 확인한 뒤 오디오 포함을 따로 시험하는 편이 원인 분리에 유리하다.

## License / third-party

이 폴더의 UI와 연결 코드는 NBA Live 06 모딩을 위한 독립 작성물이다. FFmpeg와 NihAV는 별도 프로젝트이며 각자의 라이선스와 배포 조건을 따른다. 이 저장소에는 해당 도구의 실행 바이너리를 포함하지 않는다.
