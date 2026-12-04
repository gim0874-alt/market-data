# market-data (공개 저장소)
주가·환율을 Actions로 수집해 `data/prices.json`에 저장합니다. 개인 정보는 절대 넣지 않습니다.

## 시험 순서
1. Actions 탭 → "시세 수집" → Run workflow
2. 로그에서 OK/FAIL 확인, `data/prices.json` 값 확인
3. 3개 모두 OK이면 `config/symbols.json`에 종목을 추가

## 실패 시 동작
- 출처 2곳을 순서대로 시도하고 각 2회 재시도
- 전부 실패하면 이전 값을 그대로 두고 `stale: true` 표시
- 이전 값 대비 ±40% 이상이면 이상값으로 거부
- 전 종목이 실패하면 파일을 쓰지 않고 워크플로를 실패 처리(알림 메일)

## 주의
- 일 종가 기준입니다. 실시간이 아닙니다.
- Yahoo 등 무료 출처는 비공식이라 언제든 바뀔 수 있습니다.

## 대시보드
`index.html` 이 GitHub Pages로 서비스되는 대시보드입니다. 개인 데이터는 이 저장소에 없고, 사용자의 브라우저(localStorage)에만 저장됩니다. 시세는 같은 주소의 `data/prices.json`을 읽습니다.
