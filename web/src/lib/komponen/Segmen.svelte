<script lang="ts" generics="T">
  let {
    pilihan,
    nilai = $bindable(),
    label,
  }: { pilihan: { nilai: T; label: string }[]; nilai: T; label: string } = $props()
</script>

<div class="segmen" role="radiogroup" aria-label={label}>
  {#each pilihan as p (p.label)}
    <button type="button" role="radio" aria-checked={p.nilai === nilai} onclick={() => (nilai = p.nilai)}>
      {p.label}
    </button>
  {/each}
</div>

<style>
  .segmen {
    display: inline-flex;
    padding: 3px;
    gap: 2px;
    border-radius: 8px;
    background: var(--permukaan);
    border: 1px solid var(--garis);
  }
  button {
    border: 0;
    background: none;
    padding: 5px 12px;
    border-radius: 5px;
    font-size: 13px;
    color: var(--tinta-2);
    cursor: pointer;
  }
  button:hover {
    color: var(--tinta);
  }
  button[aria-checked='true'] {
    background: var(--sorot);
    color: var(--tinta);
    font-weight: 600;
  }
</style>
