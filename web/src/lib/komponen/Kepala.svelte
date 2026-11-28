<script lang="ts">
  import Radar from '@lucide/svelte/icons/radar'
  import GitBranch from '@lucide/svelte/icons/git-branch'
  import Info from '@lucide/svelte/icons/info'
  import Moon from '@lucide/svelte/icons/moon'
  import Sun from '@lucide/svelte/icons/sun'
  import { gantiTema, gelap } from '../tema.svelte'
</script>

<header class="kepala wrap">
  <a class="merek" href="/">
    <Radar size={20} aria-hidden="true" />
    Radar Harga Pangan
  </a>
  <nav>
    <a href="https://github.com/luciferdana/radar-harga-pangan"><GitBranch size={16} aria-hidden="true" />Repositori</a>
    <a href="/docs"><Info size={16} aria-hidden="true" />API</a>
    <button type="button" onclick={gantiTema} aria-label={gelap() ? 'Ganti ke tema terang' : 'Ganti ke tema gelap'}>
      {#if gelap()}<Sun size={16} aria-hidden="true" />{:else}<Moon size={16} aria-hidden="true" />{/if}
    </button>
  </nav>
</header>

<style>
  .kepala {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 16px;
    padding: 18px 0;
    border-bottom: 1px solid var(--garis);
  }
  .merek {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    font-weight: 600;
    letter-spacing: -0.01em;
    text-decoration: none;
  }
  .merek :global(svg) {
    color: var(--seri);
  }
  nav {
    display: flex;
    align-items: center;
    gap: 4px;
  }
  nav a,
  nav button {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 6px 10px;
    border-radius: 6px;
    border: 0;
    background: none;
    color: var(--tinta-2);
    text-decoration: none;
    font-size: 14px;
    cursor: pointer;
  }
  nav a:hover,
  nav button:hover {
    background: var(--sorot);
    color: var(--tinta);
  }
  @media (max-width: 480px) {
    nav a {
      font-size: 0;
      gap: 0;
    }
  }
</style>
