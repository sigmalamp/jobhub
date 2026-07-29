<script lang="ts">
  import { onMount } from 'svelte'
  import {
    downloadVacanciesCsv,
    fetchVacancies,
    refreshVacancies,
    type Vacancy,
    type VacancyListResponse,
  } from './lib/api'
  import { applyTheme, cycleTheme, readTheme, themeLabel, type ThemeMode } from './lib/theme'

  let category = $state('all')
  let source = $state('all')
  let q = $state('')
  let page = $state(1)
  let pages = $state(0)
  let items = $state<Vacancy[]>([])
  let total = $state(0)
  let cachedAt = $state<string | null>(null)
  let sourceErrors = $state<Record<string, string>>({})
  let loading = $state(false)
  let refreshing = $state(false)
  let exporting = $state(false)
  let error = $state<string | null>(null)
  let theme = $state<ThemeMode>('system')

  const SOURCE_LABEL: Record<string, string> = {
    hh: 'HH',
    habr: 'Хабр',
    trudvsem: 'Работа России',
    superjob: 'SuperJob',
    geekjob: 'GeekJob',
    rabota: 'Работа.ру',
  }

  const FORMAT_LABEL: Record<string, string> = {
    office: 'офис',
    remote: 'удалёнка',
    hybrid: 'гибрид',
    unknown: '',
  }

  async function load() {
    loading = true
    error = null
    try {
      const data: VacancyListResponse = await fetchVacancies({
        category,
        source,
        q: q.trim() || undefined,
        page,
      })
      items = data.items
      total = data.total
      page = data.page
      pages = data.pages
      cachedAt = data.cached_at
      sourceErrors = data.sources || {}
    } catch (e) {
      error = e instanceof Error ? e.message : String(e)
    } finally {
      loading = false
    }
  }

  function loadFromStart() {
    page = 1
    return load()
  }

  async function onRefresh() {
    refreshing = true
    error = null
    page = 1
    try {
      await refreshVacancies()
      await load()
    } catch (e) {
      error = e instanceof Error ? e.message : String(e)
    } finally {
      refreshing = false
    }
  }

  async function onExportCsv() {
    exporting = true
    error = null
    try {
      await downloadVacanciesCsv({
        category,
        source,
        q: q.trim() || undefined,
      })
    } catch (e) {
      error = e instanceof Error ? e.message : String(e)
    } finally {
      exporting = false
    }
  }

  function goPage(next: number) {
    if (next < 1 || (pages > 0 && next > pages)) return
    page = next
    return load()
  }

  function onThemeToggle() {
    theme = cycleTheme(theme)
  }

  onMount(() => {
    theme = readTheme()
    applyTheme(theme)
    return load()
  })

  function formatTime(iso: string | null): string {
    if (!iso) return 'ещё не обновляли'
    try {
      return new Date(iso).toLocaleString('ru-RU')
    } catch {
      return iso
    }
  }

  function sourceKey(key: string): string {
    return key.includes(':') ? key.split(':', 1)[0] : key
  }

  function friendlyErr(msg: string): string {
    return msg || 'неизвестная ошибка'
  }

  function emptyHint(): string {
    if (source !== 'all') {
      const err =
        sourceErrors[source] ||
        Object.entries(sourceErrors).find(([k]) => sourceKey(k) === source)?.[1]
      if (err) {
        return `${SOURCE_LABEL[source] ?? source} сейчас недоступен: ${friendlyErr(err)}`
      }
    }
    return 'Пусто. Подожди автообновление или нажми «Обновить».'
  }
</script>

<main class="page">
  <header class="hero">
    <p class="brand">JobHub</p>
    <h1>Актуальные вакансии под твои правила</h1>
    <p class="lede">
      Java · Python · Go · DevOps — Junior/Middle · СПб офис/remote · РФ remote · плюс удалённые
      IT-смежные роли и подработки · HH, Хабр, SuperJob, Работа России, GeekJob, Работа.ру
    </p>
    <div class="cta">
      <button class="primary" onclick={onRefresh} disabled={refreshing}>
        {refreshing ? 'Собираю…' : 'Обновить'}
      </button>
      <button class="ghost" onclick={onExportCsv} disabled={exporting || loading || total === 0}>
        {exporting ? 'CSV…' : 'CSV'}
      </button>
      <button
        class="ghost theme-btn"
        type="button"
        onclick={onThemeToggle}
        aria-label="Тема: {themeLabel(theme)}. Переключить"
        title="Тема: {themeLabel(theme)}"
      >
        {themeLabel(theme)}
      </button>
      <span class="meta">обновлено: {formatTime(cachedAt)} · {total} шт.</span>
    </div>
  </header>

  <section class="filters" aria-label="Фильтры">
    <label>
      Направление
      <select bind:value={category} onchange={loadFromStart}>
        <option value="all">Все</option>
        <option value="it">IT (Java/Python/Go/DevOps)</option>
        <option value="other">IT-смежные / подработки (remote)</option>
      </select>
    </label>
    <label>
      Источник
      <select bind:value={source} onchange={loadFromStart}>
        <option value="all">Все</option>
        <option value="hh">HH</option>
        <option value="habr">Хабр Карьера</option>
        <option value="superjob">SuperJob</option>
        <option value="trudvsem">Работа России</option>
        <option value="geekjob">GeekJob</option>
        <option value="rabota">Работа.ру</option>
      </select>
    </label>
    <label class="grow">
      Поиск
      <input
        type="search"
        placeholder="Python, DevOps, QA…"
        bind:value={q}
        onkeydown={(e) => e.key === 'Enter' && loadFromStart()}
      />
    </label>
    <button class="ghost" onclick={loadFromStart} disabled={loading}>Найти</button>
  </section>

  {#if error}
    <p class="banner err" role="alert">{error}</p>
  {/if}

  {#if Object.keys(sourceErrors).length}
    <div class="banner warn" role="status">
      <p class="banner-title">Часть источников с ошибками</p>
      <ul>
        {#each Object.entries(sourceErrors) as [k, v]}
          {#if v}
            <li>
              <strong>{SOURCE_LABEL[sourceKey(k)] ?? k}</strong>: {friendlyErr(v)}
            </li>
          {/if}
        {/each}
      </ul>
    </div>
  {/if}

  <section class="list" aria-live="polite" aria-busy={loading}>
    {#if loading && !items.length}
      <div class="empty loading" aria-label="Загрузка">
        <span class="pulse-bar" aria-hidden="true"></span>
        <p>Загружаю…</p>
      </div>
    {:else if !items.length}
      <div class="empty">
        <p class="empty-title">Ничего не нашлось</p>
        <p>{emptyHint()}</p>
      </div>
    {:else}
      {#each items as v, i (v.id)}
        <a class="row" href={v.url} target="_blank" rel="noreferrer" style="--i: {i}">
          <div class="row-top">
            <span class="src">{SOURCE_LABEL[v.source] ?? v.source}</span>
            <span class="cat">{v.category === 'it' ? 'IT' : 'Remote'}</span>
            {#if FORMAT_LABEL[v.work_format]}
              <span class="fmt">{FORMAT_LABEL[v.work_format]}</span>
            {/if}
          </div>
          <h2>{v.title}</h2>
          <p class="sub">
            {[v.company, v.city, v.salary, v.experience].filter(Boolean).join(' · ')}
          </p>
        </a>
      {/each}
    {/if}
  </section>

  {#if pages > 1}
    <nav class="pager" aria-label="Страницы">
      <button class="ghost" disabled={loading || page <= 1} onclick={() => goPage(page - 1)}>
        Назад
      </button>
      <span class="pager-meta">{page} <span aria-hidden="true">/</span> {pages}</span>
      <button class="ghost" disabled={loading || page >= pages} onclick={() => goPage(page + 1)}>
        Вперёд
      </button>
    </nav>
  {/if}
</main>

<style>
  .page {
    max-width: 880px;
    margin: 0 auto;
    padding: 2.75rem 1.25rem 5rem;
  }

  .hero {
    position: relative;
    margin-bottom: 2.25rem;
    padding-bottom: 1.75rem;
    border-bottom: 1px solid var(--line);
    animation: rise 0.65s cubic-bezier(0.22, 1, 0.36, 1) both;
  }

  .hero::after {
    content: '';
    position: absolute;
    left: 0;
    bottom: -1px;
    width: 4.5rem;
    height: 2px;
    background: var(--accent);
    animation: draw 0.55s ease 0.25s both;
  }

  .brand {
    margin: 0 0 0.45rem;
    font-family: var(--display);
    font-size: clamp(3rem, 9vw, 4.75rem);
    font-weight: 700;
    letter-spacing: -0.035em;
    line-height: 0.92;
    color: var(--accent);
  }

  h1 {
    margin: 0 0 0.7rem;
    font-size: clamp(1.05rem, 2.2vw, 1.28rem);
    font-weight: 600;
    letter-spacing: -0.02em;
    line-height: 1.35;
    max-width: 24rem;
  }

  .lede {
    margin: 0 0 1.4rem;
    max-width: 38rem;
    color: var(--muted);
    font-size: 0.95rem;
    line-height: 1.55;
  }

  .cta {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.9rem 1.15rem;
  }

  .meta {
    color: var(--muted);
    font-size: 0.86rem;
  }

  button {
    border: 0;
    border-radius: var(--radius);
    padding: 0.68rem 1.15rem;
    cursor: pointer;
    transition:
      background 0.15s ease,
      border-color 0.15s ease,
      color 0.15s ease,
      transform 0.12s ease;
  }

  button:disabled {
    opacity: 0.5;
    cursor: wait;
  }

  button:not(:disabled):active {
    transform: translateY(1px);
  }

  .primary {
    background: var(--accent);
    color: var(--accent-ink);
    font-weight: 700;
  }

  .primary:not(:disabled):hover {
    background: color-mix(in srgb, var(--accent) 88%, #000);
  }

  .ghost {
    background: transparent;
    color: var(--ink);
    border: 1px solid var(--line-strong);
    align-self: end;
  }

  .ghost:not(:disabled):hover {
    border-color: var(--accent);
    color: var(--accent);
  }

  .theme-btn {
    align-self: auto;
    min-width: 6.5rem;
  }

  .filters {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 0.85rem;
    margin-bottom: 1.35rem;
    padding: 1rem;
    background: color-mix(in srgb, var(--bg1) 88%, transparent);
    border: 1px solid var(--line);
    border-radius: var(--radius);
    animation: rise 0.65s cubic-bezier(0.22, 1, 0.36, 1) 0.07s both;
  }

  .filters label {
    display: flex;
    flex-direction: column;
    gap: 0.4rem;
    font-size: 0.72rem;
    font-weight: 600;
    color: var(--muted);
    text-transform: uppercase;
    letter-spacing: 0.07em;
  }

  select,
  input {
    background: var(--bg1);
    color: var(--ink);
    border: 1px solid var(--line);
    border-radius: var(--radius);
    padding: 0.62rem 0.72rem;
    text-transform: none;
    letter-spacing: 0;
    font-size: 0.94rem;
    font-weight: 400;
  }

  select:focus-visible,
  input:focus-visible {
    border-color: var(--accent);
  }

  .banner {
    margin: 0 0 1rem;
    padding: 0.8rem 0.95rem;
    border-left: 3px solid;
    background: var(--bg1);
    font-size: 0.9rem;
    line-height: 1.45;
  }

  .banner.err {
    border-color: var(--warn);
    background: var(--warn-soft);
  }

  .banner.warn {
    border-color: var(--accent);
    color: var(--muted);
  }

  .banner-title {
    margin: 0;
    color: var(--ink);
    font-weight: 600;
  }

  .banner ul {
    margin: 0.45rem 0 0;
    padding-left: 1.1rem;
  }

  .list {
    display: flex;
    flex-direction: column;
    animation: rise 0.65s cubic-bezier(0.22, 1, 0.36, 1) 0.12s both;
  }

  .row {
    display: block;
    padding: 1.05rem 0.65rem 1.05rem 0.85rem;
    margin: 0 -0.65rem;
    border-top: 1px solid var(--line);
    border-left: 2px solid transparent;
    text-decoration: none;
    transition:
      background 0.15s ease,
      border-color 0.15s ease,
      padding-left 0.15s ease;
    animation: rise 0.4s cubic-bezier(0.22, 1, 0.36, 1) both;
    animation-delay: calc(0.02s * min(var(--i), 12));
  }

  .row:first-child {
    border-top-color: transparent;
  }

  .row:hover,
  .row:focus-visible {
    background: color-mix(in srgb, var(--bg1) 90%, transparent);
    border-left-color: var(--accent);
    padding-left: 1.05rem;
  }

  .row-top {
    display: flex;
    flex-wrap: wrap;
    gap: 0.4rem;
    margin-bottom: 0.4rem;
  }

  .row-top span {
    font-size: 0.68rem;
    font-weight: 600;
    letter-spacing: 0.05em;
    text-transform: uppercase;
    color: var(--muted);
    border: 1px solid var(--line);
    padding: 0.12rem 0.38rem;
    border-radius: 0.15rem;
  }

  .row-top .src {
    color: var(--accent);
    border-color: color-mix(in srgb, var(--accent) 35%, var(--line));
    background: var(--accent-soft);
  }

  .row h2 {
    margin: 0 0 0.3rem;
    font-size: 1.06rem;
    font-weight: 600;
    letter-spacing: -0.015em;
    line-height: 1.35;
  }

  .sub {
    margin: 0;
    color: var(--muted);
    font-size: 0.9rem;
    line-height: 1.4;
  }

  .empty {
    padding: 2.75rem 0.25rem;
    color: var(--muted);
    border-top: 1px solid var(--line);
  }

  .empty-title {
    margin: 0 0 0.35rem;
    color: var(--ink);
    font-weight: 600;
    font-size: 1.05rem;
  }

  .empty p {
    margin: 0;
    max-width: 28rem;
    line-height: 1.5;
  }

  .empty.loading {
    display: flex;
    flex-direction: column;
    gap: 0.85rem;
  }

  .pulse-bar {
    display: block;
    width: min(14rem, 55%);
    height: 2px;
    background: linear-gradient(90deg, transparent, var(--accent), transparent);
    background-size: 200% 100%;
    animation: shimmer 1.2s ease-in-out infinite;
  }

  .pager {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 1rem;
    margin-top: 1.75rem;
    padding: 0.75rem 0.9rem;
    background: color-mix(in srgb, var(--bg1) 88%, transparent);
    border: 1px solid var(--line);
    border-radius: var(--radius);
  }

  .pager-meta {
    color: var(--muted);
    font-size: 0.88rem;
    font-variant-numeric: tabular-nums;
  }

  .pager .ghost {
    align-self: auto;
    min-width: 5.5rem;
  }

  @keyframes rise {
    from {
      opacity: 0;
      transform: translateY(12px);
    }
    to {
      opacity: 1;
      transform: none;
    }
  }

  @keyframes draw {
    from {
      transform: scaleX(0);
      transform-origin: left;
    }
    to {
      transform: scaleX(1);
      transform-origin: left;
    }
  }

  @keyframes shimmer {
    0% {
      background-position: 100% 0;
    }
    100% {
      background-position: -100% 0;
    }
  }

  @media (max-width: 720px) {
    .page {
      padding: 1.75rem 1rem 3.5rem;
    }

    .filters {
      grid-template-columns: 1fr 1fr;
    }

    .filters .grow,
    .filters > .ghost {
      grid-column: 1 / -1;
    }

    .pager .ghost {
      min-width: 0;
      flex: 1;
    }
  }
</style>
