<script lang="ts">
  import { extent, line, scaleLinear } from 'd3'

  let { nilai }: { nilai: number[] } = $props()

  const W = 96
  const H = 26
  const P = 3

  const geom = $derived.by(() => {
    const x = scaleLinear([0, nilai.length - 1], [P, W - P])
    const [lo, hi] = extent(nilai) as [number, number]
    const y = scaleLinear([lo, hi === lo ? lo + 1 : hi], [H - P, P])
    const n = nilai.length - 1
    return { d: line<number>((_, i) => x(i), (v) => y(v))(nilai) ?? '', cx: x(n), cy: y(nilai[n]) }
  })
</script>

{#if nilai.length > 1}
  <svg width={W} height={H} viewBox="0 0 {W} {H}" aria-hidden="true">
    <path d={geom.d} />
    <circle cx={geom.cx} cy={geom.cy} r="3" />
  </svg>
{/if}

<style>
  svg {
    display: block;
  }
  path {
    fill: none;
    stroke: var(--redup);
    stroke-width: 1.5;
    stroke-linejoin: round;
    stroke-linecap: round;
  }
  circle {
    fill: var(--seri);
    stroke: var(--permukaan);
    stroke-width: 1.5;
  }
</style>
