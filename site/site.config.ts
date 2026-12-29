// 사이트 이름과 주소는 이 파일에서만 고친다.
// 주소는 https://<계정>.github.io/<저장소>/ 처럼 앞부분까지 적는다. 환경 변수 SITE_URL이 있으면 그것을 쓴다(배포 워크플로가 GitHub Pages의 주소를 넣는다).
const address = new URL(`${(process.env.SITE_URL || 'https://before-boarding.example').replace(/\/+$/, '')}/`);

export const SITE = {
  name: '맡기기 전에',
  url: address.origin,
  base: address.pathname,
  description: 'AI가 애견호텔과 애견미용실로 부른 이름을 행정안전부 등록 자료와 맞춰 보고, 맡기기 전에 물어볼 것을 챙겨 드려요.',
};
