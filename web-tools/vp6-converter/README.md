# NBA Live 06 EA VP6 Converter

일반 영상 파일을 EA Multimedia 컨테이너(.vp6)로 변환하는 로컬 PC용 웹 UI + 변환 서버다. 실제 인코딩은 사용자 PC에서 수행한다.

## 빠른 설치 (Windows 10/11 64-bit)

1. 이 폴더 전체를 PC에 내려받아 압축을 푼다.
2. setup.bat을 실행한다. Python, FFmpeg, Rust, Git을 자동으로 준비하고 NihAV 소스 빌드를 진행한다.
3. C++ 빌드 도구가 없으면 설치 여부를 물어본다. 용량이 수 GB일 수 있다.
4. 준비가 끝나면 run.bat을 실행한다.
5. 브라우저에서 http://127.0.0.1:8765 접속한다.

## 자동 준비 스크립트

FFmpeg Essentials를 내려받고, Git과 Rust를 준비한 뒤 NihAV 공식 Git bundle을 내려받아 빌드한다. Rust의 Windows 빌드에 필요한 Visual Studio C++ Build Tools가 없으면 설치 여부를 묻는다. 최초 준비는 다운로드와 컴파일 때문에 시간이 걸린다. 오류가 나면 화면의 전문을 보관해 보내줘. 다운로드 캐시는 tools/cache에 남는다.

공식 안내: https://nihav.org/vp6enc.html

## EA 인코딩 예시

    nihav-encoder --input input.avi --output output.vp6 --output-format ea --ostream0 timebase=32767/983019,encoder=vp6,version=vp61,quant=60

NihAV 안내는 AVI raw YUV420 입력과 16픽셀 배수 해상도를 설명한다. EA 출력 명령은 제시하지만 원본 게임 재생 호환성은 검증하지 않았다고 명시한다.

## 구현 범위와 한계

- HTML UI, 로컬 Python 서버, FFmpeg 전처리, NihAV 실행
- YUV420 raw AVI 입력과 16픽셀 단위 패딩
- EA 출력 및 파일 선두 MVhd 시그니처 검사
- localhost(127.0.0.1) 바인딩, 업로드 2GB 제한, 임시 폴더 자동 정리

중요: MVhd 확인은 컨테이너 시작 시그니처 검사일 뿐 완전한 구조 검증이 아니다. 오디오 청크, 스트림 헤더, 프레임 타이밍과 NBA Live 06 호환성은 별도 검증이 필요하다. 반드시 원본 백업 후 게임에서 직접 테스트한다.

## 오디오 주의

오디오 포함 모드는 첫 오디오 스트림을 PCM 16-bit / 44.1 kHz / stereo로 정규화해 AVI 중간 파일에 넣고 NihAV EA 출력기에 전달한다. EA muxer와 게임의 실제 오디오 호환성은 미검증이다. 실패하면 오류 전문이 표시된다. 무음 출력은 UI에서 영상 전용을 선택한다.

## 설정

- 기본 VP6 버전: VP6.1
- 기본 FPS: 30
- 기본 quant: 40 (0~63, 숫자가 클수록 품질 우선)
- 출력 크기: 원본 비율 유지 + 16픽셀 단위 패딩

## License / third-party

이 저장소에는 FFmpeg 및 NihAV 실행 바이너리를 포함하지 않는다. 각 도구는 공식 배포처에서 내려받거나 소스 빌드하며 각자의 라이선스와 배포 조건을 따른다.

## 출력 사전 검사 (개선)

변환 서버는 이제 파일을 내려주기 전에 다음 항목을 확인한다.

- MVhd 헤더 길이, 해상도(16픽셀 배수), 프레임 수, 최대 프레임 크기, 시간축 값
- FFprobe가 인식하는 VP6 영상 스트림 및 MVhd와 스트림 해상도/프레임 수 일치
- 오디오 포함을 선택한 경우 오디오 스트림과 EA SCHl/GSTR 오디오 헤더 존재

검사를 통과하지 못하면 불완전한 파일을 변환 완료로 내려주지 않는다. 이 검사는 구조적 오류를 걸러내는 단계이며, NBA Live 06 게임 내 재생을 보증하지는 않는다.

## 현재 확인된 한계

NihAV의 공개 EA 출력 예시는 VP6 EA 컨테이너 생성법을 제공하지만, 원본 게임의 오디오 스트림과 완전히 같은 EA ADPCM R3 재인코딩·동기화가 검증된 것은 아니다. 따라서 오디오 스트림이 없거나 EA 오디오 헤더가 빠진 결과는 이제 오디오 포함 결과로 제공하지 않는다. 다음 작업은 원본 VP6의 SCHl/GSTR 및 SCDl 청크를 기준으로 오디오 패킷 구조와 타이밍을 맞추는 것이다.
