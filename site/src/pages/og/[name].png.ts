import type { APIRoute, GetStaticPaths } from 'astro';
import { KINDS, loadRegions, loadWords, SHOWN } from '../../lib/data.ts';
import { dogPicture, ogChecklist, ogDog, ogImage } from '../../lib/og.ts';
import { regionLabel } from '../../lib/view.ts';
import { josa } from '../../lib/words.ts';

type Draw = () => Uint8Array<ArrayBuffer>;

export const getStaticPaths: GetStaticPaths = () => [
  { params: { name: 'dog' }, props: { draw: dogPicture } },
  { params: { name: 'home' }, props: { draw: () => ogDog([['AI가 말한', 68], ['스포팅,', 104], ['몇 mm', 92], ['남길까요?', 92]]) } },
  ...loadWords().styles.map((s) => ({
    params: { name: `style-${s.key}` },
    props: { draw: () => ogDog([[josa(s.name, ['은', '는']), 100], ['몇 mm예요?', 92], [`말한 AI 답 ${s.answers}편`, 58], [s.with_length ? `길이 적은 답 ${s.with_length}편` : '길이 적은 답 없음', 58]]) },
  })),
  // 제목 글꼴에 없는 가운뎃점은 쓰지 않는다
  ...loadWords().regions.map((r) => ({
    params: { name: `town-${r.slug}` },
    props: { draw: () => ogDog([[`${regionLabel(r.question.text)} AI 답에`, 80], ['나온 이름', 80], ...r.styles.slice(0, 3).map((s): [string, number] => [`${s.name.split('·')[0]} ${s.answers}편`, 72])]) },
  })),
  ...SHOWN.map((kind) => ({ params: { name: `checklist-${KINDS[kind].slug}` }, props: { draw: () => ogChecklist(kind, `${KINDS[kind].choice} 전 확인 목록`) } })),
  ...SHOWN.flatMap((kind) =>
    loadRegions(kind).map((r) => ({
      params: { name: `${KINDS[kind].slug}-${r.region.slug}` },
      props: { draw: () => ogImage(kind, `${regionLabel(r.question.text)} ${KINDS[kind].noun}`, r.counts, r.place_counts) },
    })),
  ),
];

export const GET: APIRoute<{ draw: Draw }> = ({ props }) => new Response(props.draw(), { headers: { 'Content-Type': 'image/png' } });
