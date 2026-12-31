// 사이트 이름과 주소는 이 파일에서만 고친다.
// 주소는 https://<계정>.github.io/<저장소>/ 처럼 앞부분까지 적는다. 환경 변수 SITE_URL이 있으면 그것을 쓴다(배포 워크플로가 GitHub Pages의 주소를 넣는다).
const address = new URL(`${(process.env.SITE_URL || 'https://before-boarding.example').replace(/\/+$/, '')}/`);

export const SITE = {
  name: '이만큼 남겨요',
  url: address.origin,
  base: address.pathname,
  description: 'AI가 말한 스포팅, 가위컷에는 길이가 거의 없어요. 개를 쓸어 몇 mm 남길지 정하고, 미용사에게 보여 줄 말을 만들어요.',
};
