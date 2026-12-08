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


## 4:3 출력 및 오디오 길이 맞춤 (실험 기능)
- 출력 해상도 선택: 원본 유지 / 640×480 / 1280×960.
- 4:3 맞춤 방식: contain(전체 영상 보존+여백), cover(화면 채움+크롭), stretch(비율 왜곡).
- 입력 컨테이너에 포함된 오디오는 영상 길이를 기준으로 짧으면 무음 패딩, 길면 끝부분 트리밍할 수 있다. 재생 속도와 음높이는 변경하지 않는다.
- 이 기능은 입력 파일 내부의 PCM 오디오용이다. 별도 fsffs.dat의 EA ADPCM R3 패킷을 기존 VP6에 재배치하는 성공 테스트 경로는 아직 이 변환기에 통합되지 않았다.
- 640×480은 사용자가 제시한 순정 4:3 기준 후보이며, 원본 게임 인트로의 실제 규격과 동일한지는 게임 테스트로 확정한다.
