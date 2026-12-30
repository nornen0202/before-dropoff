import type { APIRoute, GetStaticPaths } from 'astro';
import { KIND_LIST, KINDS, loadIndex, loadRegions } from '../../lib/data.ts';
import { ogChecklist, ogHome, ogImage } from '../../lib/og.ts';
import { regionLabel } from '../../lib/view.ts';

type Draw = () => Uint8Array<ArrayBuffer>;
const home: Draw = () => ogHome('AI가 알려 준 호텔과 미용실', KIND_LIST.map((kind) => ({ kind, choice: KINDS[kind].choice, open: loadIndex(kind).place_counts.registered_open })));

export const getStaticPaths: GetStaticPaths = () => [
  { params: { name: 'home' }, props: { draw: home } },
  ...KIND_LIST.map((kind) => ({ params: { name: `checklist-${KINDS[kind].slug}` }, props: { draw: () => ogChecklist(kind, `${KINDS[kind].choice} 전 확인 목록`) } })),
  ...KIND_LIST.flatMap((kind) =>
    loadRegions(kind).map((r) => ({
      params: { name: `${KINDS[kind].slug}-${r.region.slug}` },
      props: { draw: () => ogImage(kind, `${regionLabel(r.question.text)} ${KINDS[kind].noun}`, r.counts, r.place_counts) },
    })),
  ),
];

export const GET: APIRoute<{ draw: Draw }> = ({ props }) => new Response(props.draw(), { headers: { 'Content-Type': 'image/png' } });
