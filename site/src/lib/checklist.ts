// 확인 목록 문구. 근거 조문은 원문과 맞춰 봤다.
import type { Kind } from './data.ts';

export interface Item {
  id: string;
  text: string;
  why: string;
  law: string;
}

export interface Checklist {
  title: string;
  description: string;
  /** 후보를 세는 말: "맡길 후보 2곳" */
  who: string;
  questions: Item[];
  dayTitle: string;
  onTheDay: Item[];
  /** 공유하는 글의 마지막 줄 */
  dayText: string;
  /** 목록 아래에 덧붙이는 안내 */
  note?: { title: string; text: string; law: string };
  dateLabel: string;
  noDate: string;
  fileName: string;
  event: (place: string | null) => string;
}

const LAW = '동물보호법';
const LAW11 = `${LAW} 시행규칙 별표 11`;
const LAW12 = `${LAW} 시행규칙 별표 12`;
const FILMED = '영상을 30일 보관하게 돼 있어요. 보호자가 자기 동물을 확인하려고 요청하면 제공할 수 있어요.';
const CCTV_LAW = `${LAW} 제87조, 시행령 별표 3, 시행규칙 별표 12 1호 카목`;
const POSTED: Item = {
  id: 'posted',
  text: '영업장에 걸린 등록증과 요금표를 봤어요',
  why: '영업장 안에 등록증과 요금표를 붙이게 돼 있어요.',
  law: `${LAW12} 1호 가목`,
};

export const CHECKLISTS: Record<Kind, Checklist> = {
  boarding: {
    title: '애견호텔에 맡기기 전 물어볼 다섯 가지',
    description: '등록번호, 밤에 돌보는 사람, 돌보는 마릿수, CCTV, 아플 때의 병원. 애견호텔에 전화로 물어볼 다섯 가지와 맡기는 날 받을 계약서 항목이에요.',
    who: '맡길 후보',
    questions: [
      {
        id: 'number',
        text: '동물위탁관리업 등록번호가 어떻게 되나요?',
        why: '광고와 계약서에 등록번호를 적게 돼 있어요.',
        law: `${LAW12} 1호 나목, 2호 바목`,
      },
      {
        id: 'night',
        text: '밤에도 사람이 있나요? 없다면 얼마나 자주 확인하나요?',
        why: '관리자가 상주하거나 수시로 확인하고, 이상이 있으면 바로 알리게 돼 있어요.',
        law: `${LAW12} 2호 바목`,
      },
      {
        id: 'staff',
        text: '지금 몇 마리를 몇 명이 돌보나요?',
        why: '개·고양이 20마리당 1명 이상 두게 돼 있어요.',
        law: `${LAW11} 2호 나목`,
      },
      {
        id: 'cctv',
        text: '맡긴 동안 CCTV 영상을 확인할 수 있나요?',
        why: `위탁관리실에 CCTV를 두고 ${FILMED}`,
        law: CCTV_LAW,
      },
      {
        id: 'sick',
        text: '아프거나 다치면 어떻게 하나요? 어느 병원으로 가나요?',
        why: '계약서에 건강 문제가 생겼을 때의 처리 방법을 적게 돼 있어요.',
        law: `${LAW12} 2호 바목`,
      },
    ],
    dayTitle: '맡기는 날 받을 것',
    onTheDay: [
      {
        id: 'contract',
        text: '계약서를 받았어요',
        why: '등록번호, 서비스 종류·기간·비용, 건강 문제 처리 방법, 찾아가지 않을 때의 처리가 적혀 있는지 보세요.',
        law: `${LAW12} 2호 바목`,
      },
      POSTED,
      {
        id: 'room',
        text: '우리 아이가 쉴 개별 공간을 봤어요',
        why: '맡는 동물마다 개별 휴식실이 있어야 해요.',
        law: `${LAW11} 2호 나목`,
      },
    ],
    dayText: '맡기는 날 받거나 확인할 것: 계약서(등록번호, 서비스 종류·기간·비용, 건강 문제 처리 방법, 찾아가지 않을 때의 처리), 등록증과 요금표, 개별 휴식 공간',
    dateLabel: '맡기는 날',
    noDate: '맡기는 날을 먼저 골라 주세요.',
    fileName: '맡기는날',
    event: (place) => (place ? `${place}에 맡기는 날` : '강아지 맡기는 날'),
  },
  grooming: {
    title: '미용 맡기기 전 물어볼 다섯 가지',
    description: '등록번호, 요금, CCTV, 미용대 고정장치, 진정제. 애견미용실에 전화로 물어볼 다섯 가지와 미용하는 날 직접 볼 것이에요.',
    who: '미용 후보',
    questions: [
      {
        id: 'number',
        text: '동물미용업 등록번호가 어떻게 되나요?',
        why: '미용업은 시·군·구에 등록하고, 광고에 등록번호를 적게 돼 있어요.',
        law: `${LAW} 제73조, 시행규칙 별표 12 1호 나목`,
      },
      {
        id: 'price',
        text: '우리 아이는 요금이 얼마인가요? 더 붙는 돈이 있나요?',
        why: '영업장과 홈페이지에 요금표를 붙이고, 광고에 서비스별 요금을 적게 돼 있어요.',
        law: `${LAW12} 1호 가목, 나목`,
      },
      {
        id: 'cctv',
        text: '미용하는 동안의 CCTV 영상을 볼 수 있나요?',
        why: `미용작업실에 CCTV를 두고 ${FILMED}`,
        law: CCTV_LAW,
      },
      {
        id: 'table',
        text: '미용대에 떨어지지 않게 하는 고정장치가 있나요?',
        why: '미용작업대에 동물이 떨어지는 것을 막는 고정장치를 갖추게 돼 있어요.',
        law: `${LAW11} 2호 다목`,
      },
      {
        id: 'drug',
        text: '진정제나 마취제를 쓰나요? 쓴다면 누가 쓰나요?',
        why: '미용하려고 이런 약을 쓸 때는 수의사법 같은 관련 법령의 기준을 따르게 돼 있어요.',
        law: `${LAW12} 2호 사목`,
      },
    ],
    dayTitle: '미용하는 날 볼 것',
    onTheDay: [
      POSTED,
      {
        id: 'health',
        text: '미용 전에 몸 상태를 같이 봤어요',
        why: '새로 들어온 동물은 체온, 외부 기생충과 피부병, 배설물 상태를 확인하게 돼 있어요.',
        law: `${LAW12} 1호 마목`,
      },
      {
        id: 'tools',
        text: '소독한 미용 도구를 따로 두는 것을 봤어요',
        why: '소독 장비를 갖추고, 소독한 도구와 소독하지 않은 도구를 나눠 보관하게 돼 있어요.',
        law: `${LAW11} 2호 다목, 별표 12 2호 사목`,
      },
      {
        id: 'room',
        text: '미용하는 곳과 기다리는 곳이 나뉘어 있어요',
        why: '미용작업실, 동물대기실, 고객응대실을 나누게 돼 있어요. 호텔이나 동물병원을 같이 하면 대기실과 응대실은 함께 쓸 수 있어요.',
        law: `${LAW11} 2호 다목`,
      },
    ],
    dayText: '미용하는 날 볼 것: 등록증과 요금표, 미용 전 몸 상태, 소독한 도구를 따로 두는지, 미용하는 곳과 기다리는 곳이 나뉘었는지',
    note: {
      title: '차로 찾아오는 미용이라면',
      text: '미용에 쓰는 차도 영업장으로 봐요. 그래서 등록번호를 똑같이 물어보면 돼요. 차 안에도 미용대 고정장치, 욕조와 건조기, 도구 소독 장비, 100리터 이상의 급수탱크와 오수탱크를 갖추게 돼 있어요.',
      law: `${LAW11} 2호 다목`,
    },
    dateLabel: '미용 예약일',
    noDate: '미용 예약일을 먼저 골라 주세요.',
    fileName: '미용예약',
    event: (place) => (place ? `${place} 미용 예약일` : '강아지 미용 예약일'),
  },
};

/** 공유와 일정 파일에 넣는 글. */
export function checklistText(kind: Kind, places: string[]): string {
  const list = CHECKLISTS[kind];
  return [
    places.length === 1 ? `${places[0]}에 물어볼 것` : '맡기기 전에 물어볼 것',
    ...(places.length > 1 ? [`후보: ${places.join(', ')}`] : []),
    ...list.questions.map((q, i) => `${i + 1}. ${q.text}`),
    '',
    list.dayText,
  ].join('\n');
}
