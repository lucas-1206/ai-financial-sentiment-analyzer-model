import { useEffect, useRef, useState } from 'react'
import {
  AlertTriangle,
  ArrowRight,
  BarChart3,
  Building2,
  LineChart as LineChartIcon,
  Loader2,
  RefreshCw,
  Search,
  Send,
  SplitSquareHorizontal,
} from 'lucide-react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import './index.css'

const API_BASE = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:5000'
const COLORS = {
  positive: '#34d399',
  neutral: '#fbbf24',
  negative: '#fb7185',
  lineA: '#60a5fa',
  lineB: '#a78bfa',
  panel: '#18181b',
}

function App() {
  const [page, setPage] = useState('dashboard')
  const [companies, setCompanies] = useState([])
  const [selectedTicker, setSelectedTicker] = useState('AAPL')
  const [companyData, setCompanyData] = useState(null)
  const [riskData, setRiskData] = useState(null)
  const [compareData, setCompareData] = useState(null)
  const [query, setQuery] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    async function fetchCompanies() {
      setError('')
      try {
        const data = await apiGet('/companies')
        setCompanies(data.companies || [])
        setSelectedTicker((current) => current || data.companies?.[0]?.ticker || 'AAPL')
      } catch (err) {
        setError(err.message)
      }
    }

    fetchCompanies()
  }, [])

  useEffect(() => {
    if (page === 'company' && selectedTicker) {
      loadCompany(selectedTicker)
    }
  }, [page, selectedTicker])

  async function loadCompany(ticker) {
    setLoading(true)
    setError('')
    try {
      const [sentiment, risks] = await Promise.all([
        apiGet(`/company/${ticker}/sentiment`),
        apiGet(`/company/${ticker}/risks`),
      ])
      setCompanyData(sentiment)
      setRiskData(risks)
      rememberCompany(sentiment)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  async function loadComparison(tickerA, tickerB) {
    setLoading(true)
    setError('')
    try {
      const data = await apiGet(`/compare?companies=${tickerA},${tickerB}`)
      setCompareData(data)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen bg-zinc-950 text-zinc-100">
      <Shell
        page={page}
        setPage={setPage}
        selectedTicker={selectedTicker}
        companies={companies}
      />
      <main className="mx-auto w-full max-w-7xl px-4 py-5 sm:px-6 lg:px-8">
        {error && <ErrorBanner message={error} onDismiss={() => setError('')} />}
        {page === 'dashboard' && (
          <DashboardHome
            companies={companies}
            query={query}
            setQuery={setQuery}
            onSelect={(ticker) => {
              setSelectedTicker(ticker)
              setPage('company')
            }}
          />
        )}
        {page === 'company' && (
          <CompanyDetail
            companies={companies}
            selectedTicker={selectedTicker}
            setSelectedTicker={setSelectedTicker}
            companyData={companyData}
            riskData={riskData}
            loading={loading}
            onRefresh={() => loadCompany(selectedTicker)}
          />
        )}
        {page === 'compare' && (
          <ComparePage
            companies={companies}
            compareData={compareData}
            loading={loading}
            onCompare={loadComparison}
          />
        )}
        {page === 'analyze' && <AnalyzePage />}
      </main>
    </div>
  )
}

function Shell({ page, setPage, selectedTicker, companies }) {
  const selectedCompany = companies.find((company) => company.ticker === selectedTicker)
  return (
    <header className="border-b border-zinc-800 bg-zinc-950/95">
      <div className="mx-auto flex w-full max-w-7xl flex-col gap-4 px-4 py-4 sm:px-6 lg:flex-row lg:items-center lg:justify-between lg:px-8">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-lg border border-emerald-500/30 bg-emerald-400/10">
            <BarChart3 className="h-5 w-5 text-emerald-300" />
          </div>
          <div>
            <p className="text-sm uppercase tracking-[0.18em] text-zinc-500">Earnings Risk</p>
            <h1 className="text-xl font-semibold text-zinc-50">Financial Sentiment Analyzer</h1>
          </div>
        </div>
        <nav className="flex flex-wrap gap-2">
          <NavButton active={page === 'dashboard'} onClick={() => setPage('dashboard')} icon={Search}>
            Home
          </NavButton>
          <NavButton active={page === 'company'} onClick={() => setPage('company')} icon={Building2}>
            {selectedCompany?.ticker || 'Company'}
          </NavButton>
          <NavButton active={page === 'compare'} onClick={() => setPage('compare')} icon={SplitSquareHorizontal}>
            Compare
          </NavButton>
          <NavButton active={page === 'analyze'} onClick={() => setPage('analyze')} icon={Send}>
            Analyze
          </NavButton>
        </nav>
      </div>
    </header>
  )
}

function DashboardHome({ companies, query, setQuery, onSelect }) {
  const filteredCompanies = companies.filter((company) => {
    const haystack = `${company.ticker} ${company.company_name}`.toLowerCase()
    return haystack.includes(query.toLowerCase())
  })
  const recent = getRecentCompanies().filter((item) =>
    companies.some((company) => company.ticker === item.ticker),
  )

  return (
    <div className="space-y-5">
      <section className="grid gap-4 lg:grid-cols-[1.5fr_1fr]">
        <Panel>
          <div className="flex flex-col gap-4">
            <div>
              <p className="text-sm uppercase tracking-[0.18em] text-emerald-300">Dashboard Home</p>
              <h2 className="mt-2 text-3xl font-semibold text-zinc-50">Company sentiment workspace</h2>
            </div>
            <div className="relative">
              <Search className="pointer-events-none absolute left-3 top-3 h-5 w-5 text-zinc-500" />
              <input
                value={query}
                onChange={(event) => setQuery(event.target.value)}
                placeholder="Search ticker or company"
                className="h-11 w-full rounded-lg border border-zinc-700 bg-zinc-900 pl-10 pr-3 text-sm text-zinc-100 outline-none ring-0 transition focus:border-emerald-400"
              />
            </div>
            <div className="grid gap-3 md:grid-cols-3">
              {filteredCompanies.map((company) => (
                <button
                  key={company.ticker}
                  type="button"
                  onClick={() => onSelect(company.ticker)}
                  className="rounded-lg border border-zinc-800 bg-zinc-900 p-4 text-left transition hover:border-emerald-400/70 hover:bg-zinc-900/70"
                >
                  <div className="flex items-center justify-between gap-3">
                    <div>
                      <p className="text-lg font-semibold text-zinc-50">{company.ticker}</p>
                      <p className="mt-1 min-h-10 text-sm text-zinc-400">{company.company_name}</p>
                    </div>
                    <ArrowRight className="h-5 w-5 text-zinc-500" />
                  </div>
                  <p className="mt-4 text-sm text-zinc-500">{company.quarters.length} quarters available</p>
                </button>
              ))}
            </div>
          </div>
        </Panel>
        <Panel>
          <SectionTitle eyebrow="Coverage" title="Available transcript set" />
          <div className="mt-4 grid gap-3">
            <Metric label="Companies" value={companies.length} tone="emerald" />
            <Metric
              label="Quarters"
              value={companies.reduce((total, company) => total + company.quarters.length, 0)}
              tone="amber"
            />
            <Metric label="Model" value="Linear SVM" tone="blue" />
          </div>
        </Panel>
      </section>
      <Panel>
        <SectionTitle eyebrow="Recently Analyzed" title="Local session history" />
        <div className="mt-4 grid gap-3 md:grid-cols-3">
          {(recent.length ? recent : companies.slice(0, 3)).map((company) => (
            <button
              key={company.ticker}
              type="button"
              onClick={() => onSelect(company.ticker)}
              className="rounded-lg border border-zinc-800 bg-zinc-900 px-4 py-3 text-left transition hover:border-zinc-600"
            >
              <p className="font-semibold text-zinc-50">{company.ticker}</p>
              <p className="mt-1 text-sm text-zinc-400">{company.company_name}</p>
            </button>
          ))}
        </div>
      </Panel>
    </div>
  )
}

function CompanyDetail({
  companies,
  selectedTicker,
  setSelectedTicker,
  companyData,
  riskData,
  loading,
  onRefresh,
}) {
  const history = companyData?.history || []
  const latest = companyData?.latest?.sentiment
  const latestDistribution = distributionData(latest?.sentiment_distribution)
  const riskThemes = riskChartData(riskData?.risk_themes || [])
  const flaggedShifts = companyData?.summary?.flagged_shifts || []

  return (
    <div className="space-y-5">
      <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
        <div>
          <p className="text-sm uppercase tracking-[0.18em] text-zinc-500">Company Detail</p>
          <h2 className="mt-1 text-3xl font-semibold text-zinc-50">
            {companyData?.company || selectedTicker}
          </h2>
        </div>
        <div className="flex flex-wrap gap-2">
          <select
            value={selectedTicker}
            onChange={(event) => setSelectedTicker(event.target.value)}
            className="h-10 rounded-lg border border-zinc-700 bg-zinc-900 px-3 text-sm text-zinc-100 outline-none"
          >
            {companies.map((company) => (
              <option key={company.ticker} value={company.ticker}>
                {company.ticker} - {company.company_name}
              </option>
            ))}
          </select>
          <IconButton onClick={onRefresh} icon={RefreshCw} label="Refresh" />
        </div>
      </div>
      {loading && <LoadingPanel />}
      {!loading && companyData && (
        <>
          <div className="grid gap-4 md:grid-cols-4">
            <Metric label="Trend" value={companyData.summary.trend_direction} tone="emerald" />
            <Metric label="Quarters" value={companyData.summary.quarters_analyzed} tone="blue" />
            <Metric label="Net tone change" value={formatSigned(companyData.summary.net_tone_change)} tone="amber" />
            <Metric label="Latest quarter" value={companyData.latest.quarter} tone="rose" />
          </div>
          {flaggedShifts.length > 0 && (
            <ToneAlert flaggedShifts={flaggedShifts} />
          )}
          <div className="grid gap-4 xl:grid-cols-[1.4fr_1fr]">
            <Panel>
              <SectionTitle eyebrow="Sentiment" title="Quarterly score trend" icon={LineChartIcon} />
              <ChartFrame>
                {(width, height) => (
                  <LineChart width={width} height={height} data={history}>
                    <CartesianGrid stroke="#27272a" vertical={false} />
                    <XAxis dataKey="quarter" stroke="#a1a1aa" />
                    <YAxis stroke="#a1a1aa" domain={[-1, 1]} />
                    <Tooltip content={<ChartTooltip />} />
                    <Line
                      type="monotone"
                      dataKey="overall_sentiment_score"
                      name="Sentiment score"
                      stroke={COLORS.positive}
                      strokeWidth={3}
                      dot={{ r: 4 }}
                    />
                  </LineChart>
                )}
              </ChartFrame>
            </Panel>
            <Panel>
              <SectionTitle eyebrow="Latest Mix" title="Sentiment distribution" />
              <ChartFrame>
                {(width, height) => (
                  <PieChart width={width} height={height}>
                    <Pie data={latestDistribution} dataKey="value" nameKey="name" innerRadius={54} outerRadius={92}>
                      {latestDistribution.map((entry) => (
                        <Cell key={entry.name} fill={COLORS[entry.name]} />
                      ))}
                    </Pie>
                    <Tooltip content={<ChartTooltip />} />
                    <Legend />
                  </PieChart>
                )}
              </ChartFrame>
            </Panel>
          </div>
          <div className="grid gap-4 xl:grid-cols-[1fr_1fr]">
            <Panel>
              <SectionTitle eyebrow="Risk Themes" title="Latest quarter breakdown" />
              {riskData?.risk_analysis?.available === false && (
                <p className="mt-2 text-sm text-amber-300">{riskData.risk_analysis.error}</p>
              )}
              <ChartFrame>
                {(width, height) => (
                  <BarChart width={width} height={height} data={riskThemes}>
                    <CartesianGrid stroke="#27272a" vertical={false} />
                    <XAxis dataKey="category" stroke="#a1a1aa" />
                    <YAxis stroke="#a1a1aa" allowDecimals={false} />
                    <Tooltip content={<ChartTooltip />} />
                    <Bar dataKey="mentions" fill="#f59e0b" radius={[4, 4, 0, 0]} />
                  </BarChart>
                )}
              </ChartFrame>
            </Panel>
            <Panel>
              <SectionTitle eyebrow="Executive Summary" title="Latest transcript" />
              <div className="mt-4 space-y-3">
                {(riskData?.executive_summary || []).map((sentence, index) => (
                  <p key={sentence} className="rounded-lg border border-zinc-800 bg-zinc-900 p-3 text-sm text-zinc-300">
                    {index + 1}. {sentence}
                  </p>
                ))}
              </div>
            </Panel>
          </div>
          <SentenceTables latest={latest} />
        </>
      )}
    </div>
  )
}

function ComparePage({ companies, compareData, loading, onCompare }) {
  const [tickerA, setTickerA] = useState('AAPL')
  const [tickerB, setTickerB] = useState('MSFT')

  return (
    <div className="space-y-5">
      <Panel>
        <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
          <SectionTitle eyebrow="Compare" title="Side-by-side sentiment trends" icon={SplitSquareHorizontal} />
          <div className="flex flex-wrap gap-2">
            <CompanySelect companies={companies} value={tickerA} onChange={setTickerA} />
            <CompanySelect companies={companies} value={tickerB} onChange={setTickerB} />
            <IconButton label="Compare" icon={BarChart3} onClick={() => onCompare(tickerA, tickerB)} />
          </div>
        </div>
      </Panel>
      {loading && <LoadingPanel />}
      {compareData && (
        <Panel>
          <ChartFrame tall>
            {(width, height) => (
              <LineChart width={width} height={height} data={compareData.comparison}>
                <CartesianGrid stroke="#27272a" vertical={false} />
                <XAxis dataKey="quarter" stroke="#a1a1aa" />
                <YAxis stroke="#a1a1aa" domain={[-1, 1]} />
                <Tooltip content={<ChartTooltip />} />
                <Legend />
                <Line
                  type="monotone"
                  dataKey="overall_sentiment_score_a"
                  name={compareData.companies[0]?.ticker}
                  stroke={COLORS.lineA}
                  strokeWidth={3}
                />
                <Line
                  type="monotone"
                  dataKey="overall_sentiment_score_b"
                  name={compareData.companies[1]?.ticker}
                  stroke={COLORS.lineB}
                  strokeWidth={3}
                />
              </LineChart>
            )}
          </ChartFrame>
          <DataTable rows={compareData.comparison} />
        </Panel>
      )}
    </div>
  )
}

function AnalyzePage() {
  const [text, setText] = useState(
    'Revenue improved significantly this quarter. Management warned that demand may weaken next quarter. Operating expenses remained flat.',
  )
  const [result, setResult] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  async function analyzeText() {
    setLoading(true)
    setError('')
    try {
      const data = await apiPost('/analyze', { transcript_text: text })
      setResult(data)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="space-y-5">
      {error && <ErrorBanner message={error} onDismiss={() => setError('')} />}
      <Panel>
        <div className="flex flex-col gap-4">
          <SectionTitle eyebrow="Analyze" title="Transcript analyzer" icon={Send} />
          <textarea
            value={text}
            onChange={(event) => setText(event.target.value)}
            className="min-h-56 rounded-lg border border-zinc-700 bg-zinc-900 p-4 text-sm leading-6 text-zinc-100 outline-none focus:border-emerald-400"
          />
          <div>
            <IconButton icon={Send} label={loading ? 'Analyzing' : 'Analyze transcript'} onClick={analyzeText} disabled={loading} />
          </div>
        </div>
      </Panel>
      {loading && <LoadingPanel />}
      {result && (
        <div className="grid gap-4 xl:grid-cols-[1fr_1fr]">
          <Panel>
            <SectionTitle eyebrow="Sentiment" title={result.sentiment.overall_sentiment} />
            <ChartFrame>
              {(width, height) => (
                <PieChart width={width} height={height}>
                  <Pie data={distributionData(result.sentiment.sentiment_distribution)} dataKey="value" nameKey="name" innerRadius={54} outerRadius={92}>
                    {distributionData(result.sentiment.sentiment_distribution).map((entry) => (
                      <Cell key={entry.name} fill={COLORS[entry.name]} />
                    ))}
                  </Pie>
                  <Tooltip content={<ChartTooltip />} />
                  <Legend />
                </PieChart>
              )}
            </ChartFrame>
          </Panel>
          <Panel>
            <SectionTitle eyebrow="Risk" title="Themes and summary" />
            {result.risk_analysis.available === false && (
              <p className="mt-2 text-sm text-amber-300">{result.risk_analysis.error}</p>
            )}
            <div className="mt-4 space-y-3">
              {result.executive_summary.map((sentence) => (
                <p key={sentence} className="rounded-lg border border-zinc-800 bg-zinc-900 p-3 text-sm text-zinc-300">
                  {sentence}
                </p>
              ))}
            </div>
          </Panel>
          <div className="xl:col-span-2">
            <SentenceTables latest={result.sentiment} />
          </div>
        </div>
      )}
    </div>
  )
}

function SentenceTables({ latest }) {
  if (!latest) return null
  return (
    <div className="grid gap-4 xl:grid-cols-2">
      <SentenceList title="Most positive sentences" rows={latest.most_positive_sentences || []} />
      <SentenceList title="Most negative sentences" rows={latest.most_negative_sentences || []} />
    </div>
  )
}

function SentenceList({ title, rows }) {
  return (
    <Panel>
      <SectionTitle eyebrow="Sentence Detail" title={title} />
      <div className="mt-4 overflow-hidden rounded-lg border border-zinc-800">
        {rows.map((row, index) => (
          <div key={`${row.text}-${index}`} className="border-b border-zinc-800 bg-zinc-900 p-4 last:border-b-0">
            <div className="flex items-center justify-between gap-3">
              <span className={`rounded px-2 py-1 text-xs font-semibold ${sentimentBadge(row.sentiment)}`}>
                {row.sentiment}
              </span>
              <span className="text-xs text-zinc-500">{formatPct(row.confidence)} confidence</span>
            </div>
            <p className="mt-3 text-sm leading-6 text-zinc-300">{row.text}</p>
          </div>
        ))}
      </div>
    </Panel>
  )
}

function DataTable({ rows }) {
  return (
    <div className="mt-5 overflow-x-auto rounded-lg border border-zinc-800">
      <table className="min-w-full divide-y divide-zinc-800 text-sm">
        <thead className="bg-zinc-900 text-zinc-400">
          <tr>
            <th className="px-4 py-3 text-left font-medium">Quarter</th>
            <th className="px-4 py-3 text-left font-medium">A sentiment</th>
            <th className="px-4 py-3 text-left font-medium">B sentiment</th>
            <th className="px-4 py-3 text-left font-medium">A positive</th>
            <th className="px-4 py-3 text-left font-medium">B positive</th>
            <th className="px-4 py-3 text-left font-medium">Negative gap</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-zinc-800 bg-zinc-950">
          {rows.map((row) => (
            <tr key={row.quarter}>
              <td className="px-4 py-3 text-zinc-300">{row.quarter}</td>
              <td className="px-4 py-3 text-zinc-300">{row.overall_sentiment_a}</td>
              <td className="px-4 py-3 text-zinc-300">{row.overall_sentiment_b}</td>
              <td className="px-4 py-3 text-zinc-300">{formatPct(row.pct_positive_a / 100)}</td>
              <td className="px-4 py-3 text-zinc-300">{formatPct(row.pct_positive_b / 100)}</td>
              <td className="px-4 py-3 text-zinc-300">{formatSigned(row.negative_gap_a_minus_b)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function Panel({ children }) {
  return <section className="rounded-lg border border-zinc-800 bg-zinc-950 p-5 shadow-sm">{children}</section>
}

function SectionTitle({ eyebrow, title, icon: Icon }) {
  return (
    <div className="flex items-center gap-3">
      {Icon && (
        <div className="flex h-9 w-9 items-center justify-center rounded-lg border border-zinc-700 bg-zinc-900">
          <Icon className="h-4 w-4 text-emerald-300" />
        </div>
      )}
      <div>
        <p className="text-xs uppercase tracking-[0.16em] text-zinc-500">{eyebrow}</p>
        <h3 className="mt-1 text-lg font-semibold text-zinc-50">{title}</h3>
      </div>
    </div>
  )
}

function Metric({ label, value, tone }) {
  const toneClass = {
    emerald: 'text-emerald-300',
    amber: 'text-amber-300',
    blue: 'text-blue-300',
    rose: 'text-rose-300',
  }[tone]
  return (
    <div className="rounded-lg border border-zinc-800 bg-zinc-900 px-4 py-3">
      <p className="text-xs uppercase tracking-[0.14em] text-zinc-500">{label}</p>
      <p className={`mt-2 text-2xl font-semibold capitalize ${toneClass}`}>{value}</p>
    </div>
  )
}

function NavButton({ active, onClick, icon: Icon, children }) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={`inline-flex h-10 items-center gap-2 rounded-lg border px-3 text-sm font-medium transition ${
        active
          ? 'border-emerald-400 bg-emerald-400/10 text-emerald-200'
          : 'border-zinc-800 bg-zinc-900 text-zinc-300 hover:border-zinc-600'
      }`}
    >
      <Icon className="h-4 w-4" />
      {children}
    </button>
  )
}

function IconButton({ icon: Icon, label, onClick, disabled = false }) {
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={disabled}
      className="inline-flex h-10 items-center gap-2 rounded-lg border border-emerald-500/60 bg-emerald-400/10 px-3 text-sm font-medium text-emerald-100 transition hover:bg-emerald-400/20 disabled:cursor-not-allowed disabled:opacity-60"
    >
      <Icon className={`h-4 w-4 ${disabled ? 'animate-spin' : ''}`} />
      {label}
    </button>
  )
}

function CompanySelect({ companies, value, onChange }) {
  return (
    <select
      value={value}
      onChange={(event) => onChange(event.target.value)}
      className="h-10 rounded-lg border border-zinc-700 bg-zinc-900 px-3 text-sm text-zinc-100 outline-none"
    >
      {companies.map((company) => (
        <option key={company.ticker} value={company.ticker}>
          {company.ticker}
        </option>
      ))}
    </select>
  )
}

function ToneAlert({ flaggedShifts }) {
  return (
    <div className="rounded-lg border border-amber-400/40 bg-amber-400/10 p-4">
      <div className="flex items-start gap-3">
        <AlertTriangle className="mt-0.5 h-5 w-5 text-amber-300" />
        <div>
          <p className="font-semibold text-amber-100">Tone shift detected</p>
          <div className="mt-2 space-y-1 text-sm text-amber-200">
            {flaggedShifts.map((shift) => (
              <p key={`${shift.quarter}-${shift.shift_reason}`}>
                {shift.quarter}: {shift.shift_reason}
              </p>
            ))}
          </div>
        </div>
      </div>
    </div>
  )
}

function ErrorBanner({ message, onDismiss }) {
  return (
    <div className="mb-4 flex items-center justify-between gap-4 rounded-lg border border-rose-500/40 bg-rose-500/10 p-4 text-sm text-rose-100">
      <span>{message}</span>
      <button type="button" onClick={onDismiss} className="text-rose-200 hover:text-white">
        Dismiss
      </button>
    </div>
  )
}

function LoadingPanel() {
  return (
    <Panel>
      <div className="flex h-28 items-center justify-center gap-3 text-zinc-400">
        <Loader2 className="h-5 w-5 animate-spin" />
        Loading analysis
      </div>
    </Panel>
  )
}

function ChartFrame({ children, tall = false }) {
  const ref = useRef(null)
  const height = tall ? 384 : 288
  const [width, setWidth] = useState(0)

  useEffect(() => {
    if (!ref.current) return

    const updateWidth = () => {
      const nextWidth = Math.floor(ref.current.getBoundingClientRect().width)
      setWidth(Math.max(nextWidth, 1))
    }

    updateWidth()
    const observer = new ResizeObserver(updateWidth)
    observer.observe(ref.current)
    return () => observer.disconnect()
  }, [])

  return (
    <div
      ref={ref}
      className={`mt-4 w-full min-w-0 ${tall ? 'h-96' : 'h-72'}`}
      style={{ minHeight: height }}
    >
      {width > 1 && children(width, height)}
    </div>
  )
}

function ChartTooltip({ active, payload, label }) {
  if (!active || !payload?.length) return null
  return (
    <div className="rounded-lg border border-zinc-700 bg-zinc-950 px-3 py-2 text-sm shadow-xl">
      {label && <p className="mb-1 font-semibold text-zinc-200">{label}</p>}
      {payload.map((item) => (
        <p key={item.name} className="text-zinc-300">
          {item.name}: {typeof item.value === 'number' ? item.value.toFixed(3) : item.value}
        </p>
      ))}
    </div>
  )
}

function distributionData(distribution = {}) {
  return ['positive', 'neutral', 'negative'].map((name) => ({
    name,
    value: Number(distribution[name] || 0),
  }))
}

function riskChartData(themes) {
  if (!themes.length) {
    return [{ category: 'none', mentions: 0 }]
  }
  return themes.map((theme) => ({
    category: String(theme.category || theme.theme).replace('_', ' '),
    mentions: Number(theme.mentions || theme.evidence_quotes?.length || 1),
  }))
}

function sentimentBadge(sentiment) {
  if (sentiment === 'positive') return 'bg-emerald-400/10 text-emerald-200'
  if (sentiment === 'negative') return 'bg-rose-400/10 text-rose-200'
  return 'bg-amber-400/10 text-amber-200'
}

function formatPct(value) {
  return `${Math.round(Number(value || 0) * 100)}%`
}

function formatSigned(value) {
  const number = Number(value || 0)
  return `${number > 0 ? '+' : ''}${number.toFixed(1)} pts`
}

async function apiGet(path) {
  const response = await fetch(`${API_BASE}${path}`)
  if (!response.ok) throw new Error(`API ${response.status}: ${response.statusText}`)
  return response.json()
}

async function apiPost(path, body) {
  const response = await fetch(`${API_BASE}${path}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  if (!response.ok) throw new Error(`API ${response.status}: ${response.statusText}`)
  return response.json()
}

function rememberCompany(companyData) {
  const existing = getRecentCompanies()
  const next = [
    { ticker: companyData.ticker, company_name: companyData.company },
    ...existing.filter((item) => item.ticker !== companyData.ticker),
  ].slice(0, 3)
  localStorage.setItem('recentCompanies', JSON.stringify(next))
}

function getRecentCompanies() {
  try {
    return JSON.parse(localStorage.getItem('recentCompanies') || '[]')
  } catch {
    return []
  }
}

export default App
