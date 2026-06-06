import { useEffect, useMemo, useRef, useState } from 'react'
import {
  AlertTriangle,
  ArrowUpRight,
  BarChart3,
  Building2,
  ChevronRight,
  CircleDot,
  FileText,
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
  positive: '#0f9f6e',
  neutral: '#c6841b',
  negative: '#d94f54',
  lineA: '#315efb',
  lineB: '#9b6a1d',
  grid: '#dfe5ee',
  ink: '#162033',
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
    <div className="app-shell min-h-screen text-slate-900">
      <Shell page={page} setPage={setPage} selectedTicker={selectedTicker} companies={companies} />
      <main className="mx-auto w-full max-w-[1480px] px-4 py-6 sm:px-6 lg:px-8">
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
  const totalQuarters = companies.reduce((total, company) => total + company.quarters.length, 0)

  return (
    <header className="sticky top-0 z-20 border-b border-slate-200/80 bg-white/88 shadow-sm backdrop-blur-xl">
      <div className="mx-auto flex w-full max-w-[1480px] flex-col gap-4 px-4 py-4 sm:px-6 lg:px-8">
        <div className="flex flex-col gap-4 xl:flex-row xl:items-center xl:justify-between">
          <div className="flex min-w-0 items-center gap-4">
            <div className="brand-mark">
              <BarChart3 className="h-6 w-6" />
            </div>
            <div className="min-w-0">
              <p className="eyebrow">Financial NLP Portfolio</p>
              <h1 className="truncate text-2xl font-semibold tracking-tight text-slate-950">
                Earnings Sentiment & Risk Analyzer
              </h1>
            </div>
          </div>
          <div className="grid gap-2 sm:grid-cols-3">
            <DeskStatus label="Universe" value={`${companies.length || 0} companies`} />
            <DeskStatus label="Coverage" value={`${totalQuarters || 0} quarters`} />
            <DeskStatus label="Model" value="TF-IDF + Linear SVM" />
          </div>
        </div>
        <nav className="flex flex-wrap gap-2">
          <NavButton active={page === 'dashboard'} onClick={() => setPage('dashboard')} icon={Search}>
            Overview
          </NavButton>
          <NavButton active={page === 'company'} onClick={() => setPage('company')} icon={Building2}>
            {selectedCompany?.ticker || 'Company'}
          </NavButton>
          <NavButton active={page === 'compare'} onClick={() => setPage('compare')} icon={SplitSquareHorizontal}>
            Compare
          </NavButton>
          <NavButton active={page === 'analyze'} onClick={() => setPage('analyze')} icon={Send}>
            Analyze Text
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
  const totalQuarters = companies.reduce((total, company) => total + company.quarters.length, 0)
  const latestQuarter = useMemo(() => {
    const quarters = companies.flatMap((company) => company.quarters || [])
    return quarters.at(-1)?.quarter || 'Awaiting data'
  }, [companies])

  return (
    <div className="space-y-6">
      <Hero
        eyebrow="Model Results Dashboard"
        title="A polished readout for earnings-call sentiment and risk signals."
        description="Explore transcript coverage, inspect quarterly sentiment trends, compare tickers, and run ad hoc sentence analysis from one focused ML dashboard."
        actions={<SearchBox query={query} setQuery={setQuery} />}
      />

      <div className="grid gap-4 md:grid-cols-3">
        <Metric label="Companies tracked" value={companies.length} detail="Local transcript universe" tone="blue" />
        <Metric label="Transcript quarters" value={totalQuarters} detail="Available for inference" tone="green" />
        <Metric label="Latest coverage" value={latestQuarter} detail="Most recent sample quarter" tone="gold" />
      </div>

      <div className="grid gap-6 xl:grid-cols-[1.65fr_0.75fr]">
        <Panel flush>
          <PanelHeader
            eyebrow="Coverage Universe"
            title="Company result cards"
            description="Select a ticker to open its quarterly sentiment, risk themes, and sentence-level evidence."
            icon={Building2}
          />
          {filteredCompanies.length > 0 ? (
            <div className="grid gap-px bg-slate-200/80 sm:grid-cols-2 xl:grid-cols-3">
              {filteredCompanies.map((company) => (
                <CompanyTicket key={company.ticker} company={company} onSelect={onSelect} />
              ))}
            </div>
          ) : (
            <EmptyState title="No matching companies" description="Try a different ticker or company name." />
          )}
        </Panel>

        <div className="grid gap-6">
          <Panel>
            <PanelHeader
              compact
              eyebrow="Classifier"
              title="Model Snapshot"
              description="Current frontend is wired to the saved sentiment pipeline."
              icon={CircleDot}
            />
            <div className="mt-5 space-y-3">
              <MiniFact label="Best model" value="Linear SVM" />
              <MiniFact label="Feature space" value="TF-IDF" />
              <MiniFact label="Labels" value="Positive / Neutral / Negative" />
            </div>
          </Panel>
          <Panel>
            <PanelHeader compact eyebrow="Recent" title="Session History" />
            <div className="mt-4 divide-y divide-slate-200">
              {(recent.length ? recent : companies.slice(0, 3)).map((company) => (
                <button
                  key={company.ticker}
                  type="button"
                  onClick={() => onSelect(company.ticker)}
                  className="group flex w-full items-center justify-between gap-3 py-3 text-left"
                >
                  <span>
                    <span className="block font-semibold text-slate-950">{company.ticker}</span>
                    <span className="block text-sm text-slate-500">{company.company_name}</span>
                  </span>
                  <ChevronRight className="h-4 w-4 text-slate-400 transition group-hover:translate-x-0.5 group-hover:text-blue-600" />
                </button>
              ))}
              {!companies.length && <EmptyState small title="Waiting for API data" description="Start the Flask API to load companies." />}
            </div>
          </Panel>
        </div>
      </div>
    </div>
  )
}

function CompanyTicket({ company, onSelect }) {
  const latest = company.quarters.at(-1)

  return (
    <button type="button" onClick={() => onSelect(company.ticker)} className="company-card group">
      <div className="flex items-start justify-between gap-4">
        <div>
          <p className="font-mono text-3xl font-semibold tracking-tight text-slate-950">{company.ticker}</p>
          <p className="mt-2 min-h-10 max-w-60 text-sm leading-5 text-slate-500">{company.company_name}</p>
        </div>
        <ArrowUpRight className="h-5 w-5 shrink-0 text-slate-400 transition group-hover:-translate-y-0.5 group-hover:translate-x-0.5 group-hover:text-blue-600" />
      </div>
      <div className="mt-7 flex flex-wrap items-center gap-2 text-xs">
        <span className="pill pill-blue">{company.quarters.length} quarters</span>
        <span className="pill">{latest?.quarter || 'No quarter'}</span>
      </div>
    </button>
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
    <div className="space-y-6">
      <Toolbar>
        <PanelHeader
          compact
          eyebrow="Company File"
          title={companyData?.company || selectedTicker}
          description="Quarterly sentiment trend, latest transcript mix, and extracted risk signals."
          icon={Building2}
        />
        <div className="flex flex-wrap gap-2">
          <CompanySelect companies={companies} value={selectedTicker} onChange={setSelectedTicker} wide />
          <IconButton onClick={onRefresh} icon={RefreshCw} label="Refresh" />
        </div>
      </Toolbar>

      {loading && <LoadingPanel label="Loading company analysis" />}
      {!loading && !companyData && (
        <EmptyState title="Choose a company to inspect" description="Pick a ticker from the selector to load model results." />
      )}
      {!loading && companyData && (
        <>
          <div className="grid gap-4 md:grid-cols-4">
            <Metric label="Trend" value={companyData.summary.trend_direction} detail="Quarter-over-quarter direction" tone="green" />
            <Metric label="Quarters" value={companyData.summary.quarters_analyzed} detail="Included in chart" tone="blue" />
            <Metric label="Net tone change" value={formatSigned(companyData.summary.net_tone_change)} detail="From first to latest" tone="gold" />
            <Metric label="Latest quarter" value={companyData.latest.quarter} detail="Most recent transcript" tone="red" />
          </div>

          {flaggedShifts.length > 0 && <ToneAlert flaggedShifts={flaggedShifts} />}

          <div className="grid gap-6 xl:grid-cols-[1.45fr_0.8fr]">
            <Panel>
              <PanelHeader eyebrow="Sentiment" title="Quarterly score trend" icon={LineChartIcon} />
              <ChartFrame>
                {(width, height) => (
                  <LineChart width={width} height={height} data={history} margin={{ top: 8, right: 18, left: -12, bottom: 0 }}>
                    <CartesianGrid stroke={COLORS.grid} vertical={false} />
                    <XAxis dataKey="quarter" stroke="#64748b" tickLine={false} axisLine={false} />
                    <YAxis stroke="#64748b" domain={[-1, 1]} tickLine={false} axisLine={false} />
                    <Tooltip content={<ChartTooltip />} />
                    <Line
                      type="monotone"
                      dataKey="overall_sentiment_score"
                      name="Sentiment score"
                      stroke={COLORS.positive}
                      strokeWidth={3}
                      dot={{ r: 4, fill: '#ffffff', stroke: COLORS.positive, strokeWidth: 2 }}
                      activeDot={{ r: 6 }}
                    />
                  </LineChart>
                )}
              </ChartFrame>
            </Panel>
            <Panel>
              <PanelHeader eyebrow="Latest Mix" title="Sentence distribution" />
              <ChartFrame>
                {(width, height) => (
                  <PieChart width={width} height={height}>
                    <Pie data={latestDistribution} dataKey="value" nameKey="name" innerRadius={64} outerRadius={96} paddingAngle={3}>
                      {latestDistribution.map((entry) => (
                        <Cell key={entry.name} fill={COLORS[entry.name]} />
                      ))}
                    </Pie>
                    <Tooltip content={<ChartTooltip />} />
                    <Legend iconType="circle" />
                  </PieChart>
                )}
              </ChartFrame>
            </Panel>
          </div>

          <div className="grid gap-6 xl:grid-cols-[1fr_1fr]">
            <Panel>
              <PanelHeader eyebrow="Risk Themes" title="Latest quarter breakdown" />
              {riskData?.risk_analysis?.available === false && (
                <p className="mt-3 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">
                  {riskData.risk_analysis.error}
                </p>
              )}
              <ChartFrame>
                {(width, height) => (
                  <BarChart width={width} height={height} data={riskThemes} margin={{ top: 8, right: 12, left: -12, bottom: 0 }}>
                    <CartesianGrid stroke={COLORS.grid} vertical={false} />
                    <XAxis dataKey="category" stroke="#64748b" tickLine={false} axisLine={false} />
                    <YAxis stroke="#64748b" allowDecimals={false} tickLine={false} axisLine={false} />
                    <Tooltip content={<ChartTooltip />} />
                    <Bar dataKey="mentions" fill={COLORS.lineA} radius={[8, 8, 0, 0]} />
                  </BarChart>
                )}
              </ChartFrame>
            </Panel>
            <Panel>
              <PanelHeader eyebrow="Executive Summary" title="Latest transcript" icon={FileText} />
              <NumberedList rows={riskData?.executive_summary || []} />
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
    <div className="space-y-6">
      <Toolbar>
        <PanelHeader
          compact
          eyebrow="Relative Tone"
          title="Company comparison"
          description="Compare model sentiment scores across shared quarters."
          icon={SplitSquareHorizontal}
        />
        <div className="flex flex-wrap gap-2">
          <CompanySelect companies={companies} value={tickerA} onChange={setTickerA} />
          <CompanySelect companies={companies} value={tickerB} onChange={setTickerB} />
          <IconButton label="Compare" icon={BarChart3} onClick={() => onCompare(tickerA, tickerB)} />
        </div>
      </Toolbar>
      {loading && <LoadingPanel label="Building comparison" />}
      {!loading && !compareData && (
        <EmptyState title="No comparison loaded" description="Choose two companies and run the comparison." />
      )}
      {compareData && (
        <Panel>
          <PanelHeader eyebrow="Trend Comparison" title={`${compareData.companies[0]?.ticker} vs ${compareData.companies[1]?.ticker}`} />
          <ChartFrame tall>
            {(width, height) => (
              <LineChart width={width} height={height} data={compareData.comparison} margin={{ top: 8, right: 18, left: -12, bottom: 0 }}>
                <CartesianGrid stroke={COLORS.grid} vertical={false} />
                <XAxis dataKey="quarter" stroke="#64748b" tickLine={false} axisLine={false} />
                <YAxis stroke="#64748b" domain={[-1, 1]} tickLine={false} axisLine={false} />
                <Tooltip content={<ChartTooltip />} />
                <Legend iconType="circle" />
                <Line type="monotone" dataKey="overall_sentiment_score_a" name={compareData.companies[0]?.ticker} stroke={COLORS.lineA} strokeWidth={3} />
                <Line type="monotone" dataKey="overall_sentiment_score_b" name={compareData.companies[1]?.ticker} stroke={COLORS.lineB} strokeWidth={3} />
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
    <div className="space-y-6">
      {error && <ErrorBanner message={error} onDismiss={() => setError('')} />}
      <Panel>
        <div className="flex flex-col gap-5">
          <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
            <PanelHeader
              compact
              eyebrow="Ad Hoc Review"
              title="Transcript analyzer"
              description="Paste earnings text to classify sentence sentiment and surface risk context."
              icon={Send}
            />
            <IconButton icon={loading ? Loader2 : Send} label={loading ? 'Analyzing' : 'Analyze transcript'} onClick={analyzeText} disabled={loading} />
          </div>
          <textarea
            value={text}
            onChange={(event) => setText(event.target.value)}
            className="min-h-64 resize-y rounded-2xl border border-slate-200 bg-slate-50 p-4 font-mono text-sm leading-6 text-slate-800 outline-none transition focus:border-blue-400 focus:bg-white focus:ring-4 focus:ring-blue-100"
          />
        </div>
      </Panel>
      {loading && <LoadingPanel label="Analyzing transcript" />}
      {result && (
        <div className="grid gap-6 xl:grid-cols-[0.8fr_1fr]">
          <Panel>
            <PanelHeader eyebrow="Sentiment" title={result.sentiment.overall_sentiment} />
            <ChartFrame>
              {(width, height) => (
                <PieChart width={width} height={height}>
                  <Pie data={distributionData(result.sentiment.sentiment_distribution)} dataKey="value" nameKey="name" innerRadius={64} outerRadius={96} paddingAngle={3}>
                    {distributionData(result.sentiment.sentiment_distribution).map((entry) => (
                      <Cell key={entry.name} fill={COLORS[entry.name]} />
                    ))}
                  </Pie>
                  <Tooltip content={<ChartTooltip />} />
                  <Legend iconType="circle" />
                </PieChart>
              )}
            </ChartFrame>
          </Panel>
          <Panel>
            <PanelHeader eyebrow="Risk" title="Themes and summary" />
            {result.risk_analysis.available === false && (
              <p className="mt-3 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">
                {result.risk_analysis.error}
              </p>
            )}
            <NumberedList rows={result.executive_summary} />
          </Panel>
          <div className="xl:col-span-2">
            <SentenceTables latest={result.sentiment} />
          </div>
        </div>
      )}
    </div>
  )
}

function Hero({ eyebrow, title, description, actions }) {
  return (
    <section className="hero-card">
      <div className="max-w-3xl">
        <p className="eyebrow">{eyebrow}</p>
        <h2 className="mt-3 text-4xl font-semibold tracking-tight text-slate-950 sm:text-5xl">{title}</h2>
        <p className="mt-4 max-w-2xl text-base leading-7 text-slate-600">{description}</p>
      </div>
      <div className="mt-6 w-full max-w-md">{actions}</div>
    </section>
  )
}

function SentenceTables({ latest }) {
  if (!latest) return null
  return (
    <div className="grid gap-6 xl:grid-cols-2">
      <SentenceList title="Most positive sentences" rows={latest.most_positive_sentences || []} tone="positive" />
      <SentenceList title="Most negative sentences" rows={latest.most_negative_sentences || []} tone="negative" />
    </div>
  )
}

function SentenceList({ title, rows, tone }) {
  return (
    <Panel>
      <PanelHeader eyebrow="Sentence Evidence" title={title} />
      <div className="mt-5 divide-y divide-slate-200">
        {rows.length > 0 ? (
          rows.map((row, index) => (
            <div key={`${row.text}-${index}`} className="py-4 first:pt-0 last:pb-0">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <span className={`sentiment-badge ${sentimentBadge(row.sentiment || tone)}`}>{row.sentiment || tone}</span>
                <span className="font-mono text-xs text-slate-500">{formatPct(row.confidence)} confidence</span>
              </div>
              <p className="mt-3 text-sm leading-6 text-slate-700">{row.text}</p>
            </div>
          ))
        ) : (
          <EmptyState small title="No sentence evidence" description="The model did not return rows for this category." />
        )}
      </div>
    </Panel>
  )
}

function DataTable({ rows }) {
  return (
    <div className="mt-5 overflow-x-auto rounded-2xl border border-slate-200">
      <table className="min-w-full divide-y divide-slate-200 text-sm">
        <thead className="bg-slate-50 text-slate-500">
          <tr>
            <th className="px-4 py-3 text-left font-medium">Quarter</th>
            <th className="px-4 py-3 text-left font-medium">A sentiment</th>
            <th className="px-4 py-3 text-left font-medium">B sentiment</th>
            <th className="px-4 py-3 text-left font-medium">A positive</th>
            <th className="px-4 py-3 text-left font-medium">B positive</th>
            <th className="px-4 py-3 text-left font-medium">Negative gap</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-200 bg-white">
          {rows.map((row) => (
            <tr key={row.quarter} className="hover:bg-slate-50">
              <td className="px-4 py-3 font-medium text-slate-950">{row.quarter}</td>
              <td className="px-4 py-3 text-slate-600">{row.overall_sentiment_a}</td>
              <td className="px-4 py-3 text-slate-600">{row.overall_sentiment_b}</td>
              <td className="px-4 py-3 font-mono text-slate-600">{formatPct(row.pct_positive_a / 100)}</td>
              <td className="px-4 py-3 font-mono text-slate-600">{formatPct(row.pct_positive_b / 100)}</td>
              <td className="px-4 py-3 font-mono text-slate-600">{formatSigned(row.negative_gap_a_minus_b)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function Toolbar({ children }) {
  return (
    <Panel>
      <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">{children}</div>
    </Panel>
  )
}

function Panel({ children, flush = false }) {
  return <section className={`panel ${flush ? 'p-0' : 'p-5 sm:p-6'}`}>{children}</section>
}

function PanelHeader({ eyebrow, title, description, icon: Icon, compact = false }) {
  return (
    <div className={`flex min-w-0 gap-3 ${compact ? 'items-start' : 'items-center border-b border-slate-200 p-5 sm:p-6'}`}>
      {Icon && (
        <div className="icon-tile">
          <Icon className="h-5 w-5" />
        </div>
      )}
      <div className="min-w-0">
        {eyebrow && <p className="eyebrow">{eyebrow}</p>}
        <h2 className="truncate text-xl font-semibold tracking-tight text-slate-950">{title}</h2>
        {description && <p className="mt-1 max-w-2xl text-sm leading-6 text-slate-500">{description}</p>}
      </div>
    </div>
  )
}

function Metric({ label, value, detail, tone }) {
  return (
    <div className={`metric-card metric-${tone}`}>
      <p className="text-xs font-semibold uppercase tracking-[0.14em] text-slate-500">{label}</p>
      <p className="mt-3 min-h-9 break-words text-2xl font-semibold capitalize tracking-tight text-slate-950">{value}</p>
      {detail && <p className="mt-2 text-sm text-slate-500">{detail}</p>}
    </div>
  )
}

function DeskStatus({ label, value }) {
  return (
    <div className="rounded-2xl border border-slate-200 bg-slate-50/80 px-4 py-3">
      <p className="text-[11px] font-semibold uppercase tracking-[0.14em] text-slate-400">{label}</p>
      <p className="mt-1 truncate font-mono text-sm text-slate-700">{value}</p>
    </div>
  )
}

function MiniFact({ label, value }) {
  return (
    <div className="flex items-center justify-between gap-4 rounded-2xl border border-slate-200 bg-slate-50 px-4 py-3">
      <span className="text-sm text-slate-500">{label}</span>
      <span className="text-right font-semibold text-slate-950">{value}</span>
    </div>
  )
}

function SearchBox({ query, setQuery }) {
  return (
    <div className="relative w-full">
      <Search className="pointer-events-none absolute left-4 top-3.5 h-4 w-4 text-slate-400" />
      <input
        value={query}
        onChange={(event) => setQuery(event.target.value)}
        placeholder="Search ticker or company"
        className="h-12 w-full rounded-2xl border border-slate-200 bg-white pl-11 pr-4 text-sm text-slate-900 shadow-sm outline-none transition placeholder:text-slate-400 focus:border-blue-400 focus:ring-4 focus:ring-blue-100"
      />
    </div>
  )
}

function NavButton({ active, onClick, icon: Icon, children }) {
  return (
    <button type="button" onClick={onClick} className={`nav-button ${active ? 'nav-button-active' : ''}`}>
      <Icon className="h-4 w-4" />
      {children}
    </button>
  )
}

function IconButton({ icon: Icon, label, onClick, disabled = false }) {
  return (
    <button type="button" onClick={onClick} disabled={disabled} className="primary-button">
      <Icon className={`h-4 w-4 ${disabled ? 'animate-spin' : ''}`} />
      {label}
    </button>
  )
}

function CompanySelect({ companies, value, onChange, wide = false }) {
  return (
    <select
      value={value}
      onChange={(event) => onChange(event.target.value)}
      className={`h-11 rounded-2xl border border-slate-200 bg-white px-3 text-sm text-slate-900 shadow-sm outline-none transition focus:border-blue-400 focus:ring-4 focus:ring-blue-100 ${wide ? 'max-w-full sm:w-80' : 'w-32'}`}
    >
      {companies.map((company) => (
        <option key={company.ticker} value={company.ticker}>
          {wide ? `${company.ticker} - ${company.company_name}` : company.ticker}
        </option>
      ))}
    </select>
  )
}

function ToneAlert({ flaggedShifts }) {
  return (
    <div className="rounded-3xl border border-amber-200 bg-amber-50 p-5 shadow-sm">
      <div className="flex items-start gap-3">
        <div className="rounded-2xl bg-amber-100 p-2 text-amber-700">
          <AlertTriangle className="h-5 w-5" />
        </div>
        <div>
          <p className="font-semibold text-amber-950">Tone shift detected</p>
          <div className="mt-2 space-y-1 text-sm text-amber-800">
            {flaggedShifts.map((shift) => (
              <p key={`${shift.quarter}-${shift.shift_reason}`}>
                <span className="font-semibold">{shift.quarter}:</span> {shift.shift_reason}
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
    <div className="mb-5 flex items-center justify-between gap-4 rounded-3xl border border-red-200 bg-red-50 p-4 text-sm text-red-800 shadow-sm">
      <span>{message}</span>
      <button type="button" onClick={onDismiss} className="font-semibold text-red-700 hover:text-red-950">
        Dismiss
      </button>
    </div>
  )
}

function LoadingPanel({ label = 'Loading analysis' }) {
  return (
    <Panel>
      <div className="flex h-32 items-center justify-center gap-3 text-slate-500">
        <Loader2 className="h-5 w-5 animate-spin text-blue-600" />
        {label}
      </div>
    </Panel>
  )
}

function EmptyState({ title, description, small = false }) {
  return (
    <div className={`empty-state ${small ? 'py-6' : 'py-14'}`}>
      <CircleDot className="mx-auto h-6 w-6 text-slate-300" />
      <p className="mt-3 font-semibold text-slate-900">{title}</p>
      <p className="mt-1 text-sm text-slate-500">{description}</p>
    </div>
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
    <div ref={ref} className={`mt-5 w-full min-w-0 ${tall ? 'h-96' : 'h-72'}`} style={{ minHeight: height }}>
      {width > 1 && children(width, height)}
    </div>
  )
}

function ChartTooltip({ active, payload, label }) {
  if (!active || !payload?.length) return null
  return (
    <div className="rounded-2xl border border-slate-200 bg-white px-4 py-3 text-sm shadow-xl shadow-slate-950/10">
      {label && <p className="mb-1 font-semibold text-slate-950">{label}</p>}
      {payload.map((item) => (
        <p key={item.name} className="text-slate-600">
          {item.name}: {typeof item.value === 'number' ? item.value.toFixed(3) : item.value}
        </p>
      ))}
    </div>
  )
}

function NumberedList({ rows }) {
  return (
    <div className="mt-5 divide-y divide-slate-200">
      {rows.length > 0 ? (
        rows.map((sentence, index) => (
          <p key={sentence} className="py-4 text-sm leading-6 text-slate-700 first:pt-0 last:pb-0">
            <span className="mr-3 font-mono text-xs font-semibold text-blue-600">{String(index + 1).padStart(2, '0')}</span>
            {sentence}
          </p>
        ))
      ) : (
        <EmptyState small title="No summary available" description="The API did not return executive summary text." />
      )}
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
  if (sentiment === 'positive') return 'sentiment-positive'
  if (sentiment === 'negative') return 'sentiment-negative'
  return 'sentiment-neutral'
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
