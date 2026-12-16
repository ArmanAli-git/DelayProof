import React, { useState, useMemo, useEffect, useCallback } from "react";
import {
  Train, MapPin, ShieldCheck, FileText, LayoutDashboard, PlusSquare,
  ClipboardList, CheckCircle2, Building2, User, Download,
  Share2, Printer, Search, ChevronDown, Eye, ArrowRight,
  Clock, QrCode, ShieldQuestion, Loader2, XCircle
} from "lucide-react";

// ---------- API config ----------

const API_BASE = (import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000").replace(/\/$/, "");
const API_TIMEOUT_MS = 15_000;

class ApiError extends Error {
  constructor(message, status, code, payload = null) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.payload = payload;
  }
}

function errorMessage(payload, fallback) {
  const detail = payload?.detail ?? payload;
  if (typeof detail === "string") return detail;
  return detail?.message || payload?.message || fallback;
}

async function apiRequest(path, options = {}) {
  const controller = new AbortController();
  const timeout = window.setTimeout(() => controller.abort(), API_TIMEOUT_MS);
  try {
    const response = await fetch(`${API_BASE}${path}`, { ...options, signal: controller.signal });
    const contentType = response.headers.get("content-type") || "";
    const payload = contentType.includes("application/json") ? await response.json() : null;
    if (!response.ok) {
      const detail = payload?.detail;
      throw new ApiError(
        errorMessage(payload, `Request failed with status ${response.status}.`),
        response.status,
        typeof detail === "object" ? detail.code : undefined,
        payload,
      );
    }
    return payload;
  } catch (error) {
    if (error.name === "AbortError") {
      throw new ApiError("The service took too long to respond. Please try again.", 504, "client_timeout");
    }
    if (error instanceof ApiError) throw error;
    throw new ApiError("Unable to reach the backend service. Please check that it is running.", 0, "network_error");
  } finally {
    window.clearTimeout(timeout);
  }
}

function apiPost(path, body) {
  return apiRequest(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

function apiGet(path) {
  return apiRequest(path);
}

// ---------- shared data ----------

const NAV_ITEMS = [
  { key: "dashboard", label: "Dashboard", icon: LayoutDashboard },
  { key: "generate", label: "Generate", icon: PlusSquare },
  { key: "certificates", label: "My Certificates", icon: ClipboardList },
  { key: "verify", label: "Verify Certificate", icon: CheckCircle2 },
  { key: "stations", label: "Stations", icon: Building2 },
  { key: "profile", label: "Profile", icon: User },
];

const STATIONS = [
  { code: "HWH", label: "Howrah Junction (HWH)" },
  { code: "SDAH", label: "Sealdah (SDAH)" },
  { code: "DDJ", label: "Dumdum (DDJ)" },
  { code: "BWN", label: "Barddhaman (BWN)" },
  { code: "KYN", label: "Kalyani (KYN)" },
];

// ---------- helpers ----------

function minutesBetween(scheduled, actual) {
  if (!scheduled || !actual) return 0;
  const [sh, sm] = scheduled.split(":").map(Number);
  const [ah, am] = actual.split(":").map(Number);
  let diff = ah * 60 + am - (sh * 60 + sm);
  if (diff < 0) diff += 24 * 60;
  return diff;
}

function formatDuration(mins) {
  if (mins <= 0) return "On time";
  const h = Math.floor(mins / 60);
  const m = mins % 60;
  if (h === 0) return `${m} Minutes`;
  if (m === 0) return `${h} Hour${h > 1 ? "s" : ""}`;
  return `${h} Hour${h > 1 ? "s" : ""} ${m} Minutes`;
}

function stationLabel(code) {
  const found = STATIONS.find((station) => station.code === code);
  if (found) return found.label;
  return code;
}

function SearchableStationSelect({ value, onChange, label, placeholder }) {
  const [query, setQuery] = useState("");
  const [isOpen, setIsOpen] = useState(false);
  const [highlightedIndex, setHighlightedIndex] = useState(0);
  const [stations, setStations] = useState([
    { code: "NDLS", name: "New Delhi", city: "New Delhi", state: "Delhi" },
    { code: "HWH", name: "Howrah Junction", city: "Howrah", state: "West Bengal" },
    { code: "SDAH", name: "Sealdah", city: "Kolkata", state: "West Bengal" },
    { code: "CSMT", name: "Chhatrapati Shivaji Maharaj Terminus", city: "Mumbai", state: "Maharashtra" },
    { code: "SBC", name: "KSR Bengaluru", city: "Bengaluru", state: "Karnataka" },
    { code: "MAS", name: "MGR Chennai Central", city: "Chennai", state: "Tamil Nadu" },
    { code: "PNBE", name: "Patna Junction", city: "Patna", state: "Bihar" },
    { code: "BSB", name: "Varanasi Junction", city: "Varanasi", state: "Uttar Pradesh" },
    { code: "CNB", name: "Kanpur Central", city: "Kanpur", state: "Uttar Pradesh" },
    { code: "GKP", name: "Gorakhpur Junction", city: "Gorakhpur", state: "Uttar Pradesh" },
    { code: "ADI", name: "Ahmedabad Junction", city: "Ahmedabad", state: "Gujarat" },
    { code: "SC", name: "Secunderabad Junction", city: "Secunderabad", state: "Telangana" },
    { code: "PUNE", name: "Pune Junction", city: "Pune", state: "Maharashtra" },
    { code: "DDJ", name: "Dum Dum", city: "Kolkata", state: "West Bengal" },
    { code: "BWN", name: "Barddhaman Junction", city: "Barddhaman", state: "West Bengal" },
    { code: "KYN", name: "Kalyan Junction", city: "Kalyan", state: "Maharashtra" }
  ]);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    async function fetchStations() {
      setLoading(true);
      try {
        const data = await apiGet("/api/stations");
        if (Array.isArray(data) && data.length > 0) {
          setStations(data);
        }
      } catch {
        // Fallback default stations
      } finally {
        setLoading(false);
      }
    }
    void fetchStations();
  }, []);

  const selectedStation = stations.find(s => s.code === value);
  const displayValue = isOpen ? query : (selectedStation ? `${selectedStation.name} (${selectedStation.code})` : value);

  const filtered = useMemo(() => {
    if (!query.trim()) return stations.slice(0, 50);
    const q = query.trim().toLowerCase();
    return stations.filter(s =>
      s.code.toLowerCase().includes(q) ||
      s.name.toLowerCase().includes(q) ||
      (s.city && s.city.toLowerCase().includes(q)) ||
      (s.state && s.state.toLowerCase().includes(q))
    ).slice(0, 50);
  }, [stations, query]);

  const handleSelect = (s) => {
    onChange(s.code);
    setIsOpen(false);
    setQuery("");
    setHighlightedIndex(0);
  };

  const handleKeyDown = (e) => {
    if (!isOpen) {
      if (e.key === "ArrowDown" || e.key === "Enter" || e.key === " ") {
        setIsOpen(true);
        setQuery("");
        e.preventDefault();
      }
      return;
    }

    if (e.key === "ArrowDown") {
      e.preventDefault();
      setHighlightedIndex((prev) => (prev < filtered.length - 1 ? prev + 1 : prev));
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setHighlightedIndex((prev) => (prev > 0 ? prev - 1 : 0));
    } else if (e.key === "Enter") {
      e.preventDefault();
      if (filtered[highlightedIndex]) {
        handleSelect(filtered[highlightedIndex]);
      }
    } else if (e.key === "Escape") {
      setIsOpen(false);
    }
  };

  return (
    <div className="relative">
      <label className="mb-1.5 block text-xs font-semibold text-slate-700">{label}</label>
      <div className="relative">
        <input
          type="text"
          className={inputClass + " pr-8"}
          placeholder={placeholder || "Type station name, code, or city..."}
          value={displayValue}
          onChange={(e) => {
            setQuery(e.target.value);
            setIsOpen(true);
            setHighlightedIndex(0);
          }}
          onFocus={() => {
            setIsOpen(true);
            setQuery("");
            setHighlightedIndex(0);
          }}
          onBlur={() => {
            setTimeout(() => setIsOpen(false), 200);
          }}
          onKeyDown={handleKeyDown}
        />
        <ChevronDown size={16} className="pointer-events-none absolute right-3 top-3 text-slate-400" />
      </div>
      {isOpen && (
        <div className="absolute z-50 mt-1 max-h-60 w-full overflow-y-auto rounded-lg border border-slate-200 bg-white shadow-lg">
          {loading ? (
            <div className="px-4 py-3 text-xs text-slate-500 flex items-center gap-2">
              <Loader2 size={14} className="animate-spin" /> Loading stations...
            </div>
          ) : filtered.length > 0 ? (
            filtered.map((s, index) => (
              <div
                key={s.code}
                className={`cursor-pointer px-4 py-2.5 text-xs flex justify-between items-center border-b border-slate-50 last:border-0 ${
                  index === highlightedIndex ? "bg-slate-100 text-[#002147] font-semibold" : "text-slate-700 hover:bg-slate-50"
                }`}
                onMouseDown={() => handleSelect(s)}
                onMouseEnter={() => setHighlightedIndex(index)}
              >
                <div>
                  <span className="font-semibold text-[#002147]">{s.name}</span>
                  <span className="ml-1.5 text-slate-500 font-mono text-[11px]">({s.code})</span>
                </div>
                <span className="text-slate-400 text-[10px]">{s.city ? `${s.city}${s.state ? `, ${s.state}` : ""}` : ""}</span>
              </div>
            ))
          ) : (
            <div className="px-4 py-4 text-xs text-slate-400 text-center">
              No stations found matching &quot;{query}&quot;.
            </div>
          )}
        </div>
      )}
    </div>
  );
}

// ---------- shell components ----------

function Sidebar({ active, onNavigate }) {
  return (
    <aside className="w-56 shrink-0 bg-[#002147] text-white flex flex-col justify-between min-h-full shadow-lg border-r border-[#001530]">
      <div>
        <div className="flex items-center gap-3 px-5 py-6 border-b border-white/10">
          <div className="w-8 h-8 rounded-full bg-[#FFC72C] flex items-center justify-center text-[#002147] font-bold text-sm">
            IR
          </div>
          <span className="font-bold text-base tracking-wide text-white">
            RailProof
          </span>
        </div>
        <nav className="mt-4 flex flex-col gap-1 px-3">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const isActive = active === item.key;
            return (
              <button
                key={item.key}
                onClick={() => onNavigate(item.key)}
                className={`flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm text-left transition-colors ${isActive
                    ? "bg-[#FFC72C] text-[#002147] font-bold shadow"
                    : "text-slate-200 hover:bg-white/10 hover:text-white"
                  }`}
              >
                <Icon size={18} />
                {item.label}
              </button>
            );
          })}
        </nav>
      </div>
    </aside>
  );
}

function TopHeader({ active, onNavigate }) {
  const items = ["Home", "Generate", "My Certificates", "Verify"];
  const keys = { Home: "dashboard", Generate: "generate", "My Certificates": "certificates", Verify: "verify" };
  return (
    <header className="flex items-center justify-between border-b border-slate-200 bg-white px-8 py-4 shadow-sm">
      <div className="flex items-center gap-3">
        <div className="w-9 h-9 rounded-full bg-[#002147] flex items-center justify-center text-[#FFC72C] font-extrabold text-sm border-2 border-[#FFC72C]">
          IR
        </div>
        <div className="flex flex-col">
          <span className="font-bold text-[#002147] text-base tracking-wide leading-none">
            INDIAN RAILWAYS
          </span>
          <span className="text-[10px] text-gray-500 font-semibold tracking-wider uppercase">
            Delay Verification Portal
          </span>
        </div>
      </div>
      <nav className="hidden md:flex items-center gap-8 text-sm font-semibold text-gray-600">
        {items.map((label) => (
          <button
            key={label}
            onClick={() => onNavigate(keys[label])}
            className={`transition-colors ${active === keys[label] ? "text-[#002147] border-b-2 border-[#FFC72C] pb-1 font-bold" : "hover:text-[#002147]"
              }`}
          >
            {label}
          </button>
        ))}
      </nav>
    </header>
  );
}

// ---------- landing page (Indian Railways Theme) ----------

function LandingPage({ onNavigate, stats }) {
  return (
    <div className="min-h-screen bg-[#F4F6F8]">
      <TopHeader active="dashboard" onNavigate={onNavigate} />

      {/* Hero Section */}
      <section className="relative overflow-hidden bg-gradient-to-r from-[#FFF8E7] to-[#F4F6F8] px-8 py-12 lg:py-16">
        <div className="max-w-6xl mx-auto grid grid-cols-1 lg:grid-cols-2 gap-12 items-center relative z-10">

          {/* Left Column */}
          <div className="space-y-6">
            <div className="inline-flex items-center gap-2 bg-[#990000]/10 border border-[#990000]/20 text-[#990000] px-3 py-1 rounded-full text-xs font-bold uppercase tracking-wider">
              <ShieldCheck size={14} /> Official Proof Generator
            </div>
            <h1 className="text-4xl lg:text-5xl font-extrabold text-[#002147] leading-tight">
              Verified Rail Delay Certificates in Seconds
            </h1>
            <p className="text-gray-600 text-base lg:text-lg max-w-md">
              Need a digital certificate for train delays? Get instant validation for your college or office.
            </p>

            {/* CTA Buttons */}
            <div className="flex flex-wrap items-center gap-4 pt-2">
              <button
                onClick={() => onNavigate("generate")}
                className="flex items-center gap-2 bg-[#FFC72C] hover:bg-[#f0b820] text-[#002147] font-bold px-6 py-3 rounded-lg shadow-md transition-all transform hover:-translate-y-0.5"
              >
                <Train className="w-5 h-5" />
                Generate Certificate
              </button>
              <button
                onClick={() => onNavigate("verify")}
                className="flex items-center gap-2 bg-white hover:bg-gray-100 text-[#002147] font-semibold px-6 py-3 rounded-lg border border-[#002147]/20 shadow-sm transition-all"
              >
                <ShieldCheck className="w-5 h-5 text-[#002147]" />
                Verify Certificate
              </button>
            </div>
          </div>

          {/* Right Column - Locomotive Banner */}
          <div className="relative">
            <div className="rounded-2xl overflow-hidden shadow-2xl border-4 border-white relative group">
              <img
                src="https://images.unsplash.com/photo-1532105956626-9569c03602f6?auto=format&fit=crop&q=80&w=1000"
                alt="Indian Railways Express Train"
                className="w-full h-[320px] object-cover group-hover:scale-105 transition-transform duration-500"
              />
              <div className="absolute inset-0 bg-gradient-to-t from-[#002147]/80 via-transparent to-transparent flex items-end p-6">
                <span className="text-white text-sm font-medium">Indian Railways Fast Verification System</span>
              </div>
            </div>
          </div>
        </div>

        {/* Stats Bar */}
        <div className="max-w-5xl mx-auto mt-12 bg-[#002147] rounded-xl shadow-xl p-6 text-white grid grid-cols-1 md:grid-cols-3 gap-6 divide-y md:divide-y-0 md:divide-x divide-white/10">
          <div className="flex items-center gap-4 pt-4 md:pt-0">
            <div className="p-3 bg-white/10 rounded-lg">
              <FileText className="w-6 h-6 text-[#FFC72C]" />
            </div>
            <div>
              <div className="text-2xl font-bold">{stats.certificates.toLocaleString()}</div>
              <div className="text-xs text-gray-300">Certificates Generated</div>
            </div>
          </div>

          <div className="flex items-center gap-4 pt-4 md:pt-0 md:pl-6">
            <div className="p-3 bg-white/10 rounded-lg">
              <MapPin className="w-6 h-6 text-[#FFC72C]" />
            </div>
            <div>
              <div className="text-2xl font-bold">{stats.stations}</div>
              <div className="text-xs text-gray-300">Stations Covered</div>
            </div>
          </div>

          <div className="flex items-center gap-4 pt-4 md:pt-0 md:pl-6">
            <div className="p-3 bg-white/10 rounded-lg">
              <ShieldCheck className="w-6 h-6 text-[#FFC72C]" />
            </div>
            <div>
              <div className="text-2xl font-bold">{stats.verifiedPercent}%</div>
              <div className="text-xs text-gray-300">Verified Certificates</div>
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}

// ---------- generate page ----------

function ToggleGroup({ options, value, onChange }) {
  return (
    <div className="grid gap-2" style={{ gridTemplateColumns: `repeat(${options.length}, minmax(0,1fr))` }}>
      {options.map((opt) => (
        <button
          key={opt}
          type="button"
          onClick={() => onChange(opt)}
          className={`rounded-lg border px-3 py-2 text-sm font-medium transition-colors ${value === opt
              ? "border-[#002147] bg-[#002147] text-white font-bold"
              : "border-slate-200 text-slate-600 hover:bg-slate-50"
            }`}
        >
          {opt}
        </button>
      ))}
    </div>
  );
}

function Field({ label, children, optional }) {
  return (
    <div>
      <label className="mb-1.5 block text-xs font-semibold text-slate-700">
        {label} {optional && <span className="text-slate-400 font-normal">(Optional)</span>}
      </label>
      {children}
    </div>
  );
}

const inputClass =
  "w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-800 outline-none focus:border-[#002147] focus:ring-2 focus:ring-[#002147]/20";

function ErrorBanner({ message, onDismiss }) {
  if (!message) return null;
  return (
    <div className="flex items-start gap-3 rounded-lg bg-red-50 border border-red-200 px-4 py-3 text-red-700 text-sm">
      <XCircle size={18} className="shrink-0 mt-0.5 text-red-500" />
      <div className="flex-1">{message}</div>
      {onDismiss && (
        <button onClick={onDismiss} className="shrink-0 text-red-400 hover:text-red-600">✕</button>
      )}
    </div>
  );
}

function GeneratePage({ active, onNavigate, form, setForm, onGenerate, loading, error, onDismissError, delayCheckResult }) {
  const delayMins = useMemo(
    () => minutesBetween(form.scheduled, form.actual),
    [form.scheduled, form.actual]
  );
  const delayLabel = formatDuration(delayMins);

  return (
    <div className="flex min-h-screen bg-slate-50">
      <Sidebar active={active} onNavigate={onNavigate} />
      <main className="flex-1 max-w-xl px-10 py-10">
        <h1 className="text-2xl font-bold text-[#002147]">Generate Delay Certificate</h1>
        <p className="mt-1 text-sm text-slate-500">Enter your train journey details to verify official delay</p>

        <div className="mt-6 rounded-xl border border-slate-200 bg-white p-6 space-y-5 shadow-sm">
          <p className="text-sm font-bold text-[#002147] border-b pb-2">Journey Details</p>

          <ErrorBanner message={error} onDismiss={onDismissError} />

          <Field label="Passenger Name">
            <input
              className={inputClass}
              placeholder="Enter full name"
              value={form.passenger}
              onChange={(e) => setForm((f) => ({ ...f, passenger: e.target.value }))}
            />
          </Field>

          <Field label="Passenger Email" optional>
            <input
              type="email"
              className={inputClass}
              placeholder="e.g. user@gmail.com"
              value={form.email}
              onChange={(e) => setForm((f) => ({ ...f, email: e.target.value }))}
            />
          </Field>

          <Field label="Travel Mode">
            <ToggleGroup options={["Train"]} value={form.mode} onChange={(v) => setForm((f) => ({ ...f, mode: v }))} />
          </Field>

          <SearchableStationSelect
            label="From Station"
            value={form.from}
            onChange={(val) => setForm((f) => ({ ...f, from: val }))}
            placeholder="Type source station (e.g. Howrah / HWH)..."
          />

          <SearchableStationSelect
            label="To Station"
            value={form.to}
            onChange={(val) => setForm((f) => ({ ...f, to: val }))}
            placeholder="Type destination station (e.g. New Delhi / NDLS)..."
          />

          <Field label="Date of Journey">
            <input
              type="date"
              className={inputClass}
              value={form.date}
              onChange={(e) => setForm((f) => ({ ...f, date: e.target.value }))}
            />
          </Field>

          <Field label="Train Number" optional>
            <input
              className={inputClass}
              placeholder="e.g. 12837"
              value={form.trainNumber}
              onChange={(e) => setForm((f) => ({ ...f, trainNumber: e.target.value }))}
            />
          </Field>

          <div className="grid grid-cols-2 gap-4">
            <Field label="Scheduled Arrival">
              <input
                type="time"
                className={inputClass}
                value={form.scheduled}
                onChange={(e) => setForm((f) => ({ ...f, scheduled: e.target.value }))}
              />
            </Field>
            <Field label="Actual Arrival">
              <input
                type="time"
                className={inputClass}
                value={form.actual}
                onChange={(e) => setForm((f) => ({ ...f, actual: e.target.value }))}
              />
            </Field>
          </div>

          <div className="rounded-lg bg-slate-50 border border-slate-200 px-4 py-3 flex items-center justify-between">
            <div>
              <p className="text-xs font-semibold text-slate-600">Entered time difference</p>
              <p className="text-lg font-bold text-slate-700">{delayLabel}</p>
              <p className="text-xs text-slate-500">RailRadar live observed arrival data determines certificate eligibility.</p>
            </div>
            <Clock size={20} className="text-slate-500" />
          </div>

          {/* Backend-confirmed delay result shown after step 1 succeeds */}
          {delayCheckResult && (
            <div className="rounded-lg bg-green-50 border border-green-200 px-4 py-3 space-y-1">
              <p className="text-xs font-semibold text-green-700 flex items-center gap-1.5">
                <ShieldCheck size={14} /> Backend Verified Delay
              </p>
              <p className="text-base font-bold text-green-800">
                {formatDuration(delayCheckResult.delay_minutes)} ({delayCheckResult.delay_minutes} min)
              </p>
              <p className="text-xs text-green-600">{delayCheckResult.message}</p>
              <p className="text-xs text-slate-500">Status: <span className="font-semibold">{delayCheckResult.status}</span></p>
            </div>
          )}

          <button
            onClick={onGenerate}
            disabled={loading}
            className="flex w-full items-center justify-center gap-2 rounded-lg bg-[#FFC72C] text-[#002147] font-bold py-3 hover:bg-[#f0b820] shadow transition-all disabled:opacity-60 disabled:cursor-not-allowed"
          >
            {loading ? (
              <><Loader2 size={16} className="animate-spin" /> Processing…</>
            ) : (
              <>Verify Delay & Generate Certificate <ArrowRight size={16} /></>
            )}
          </button>
        </div>
      </main>
    </div>
  );
}

// ---------- certificate preview page ----------

function CertificatePreviewPage({ active, onNavigate, certificate }) {
  const [toast, setToast] = useState(null);

  useEffect(() => {
    if (!toast) return;
    const timer = window.setTimeout(() => setToast(null), 4000);
    return () => window.clearTimeout(timer);
  }, [toast]);

  if (!certificate) {
    return (
      <div className="flex min-h-screen bg-slate-50">
        <Sidebar active={active} onNavigate={onNavigate} />
        <main className="flex-1 flex flex-col items-center justify-center text-slate-500 text-sm">
          <ShieldQuestion size={48} className="text-slate-300 mb-2" />
          <p>No certificate selected. Generate a certificate first to view preview.</p>
          <button onClick={() => onNavigate("generate")} className="mt-4 px-4 py-2 bg-[#002147] text-white rounded-lg font-semibold text-xs">
            Go to Generate
          </button>
        </main>
      </div>
    );
  }

  const handleShare = async () => {
    console.log("Share button clicked");
    if (!certificate || !certificate.verificationUrl) {
      setToast("Certificate verification URL not available.");
      return;
    }
    const shareData = {
      title: 'Train Delay Certificate - DelayProof',
      text: `Official Verified Delay Certificate for ${certificate.passenger} (ID: ${certificate.id}). Delay: ${certificate.delay}.`,
      url: certificate.verificationUrl,
    };
    try {
      if (navigator.share) {
        await navigator.share(shareData);
        setToast("Certificate shared successfully!");
        return;
      }
    } catch (err) {
      if (err.name === 'AbortError') {
        console.log("Share cancelled by user");
        return;
      }
      console.error("Share error:", err);
    }

    // Fallback: Copy to clipboard
    try {
      if (navigator.clipboard && navigator.clipboard.writeText) {
        await navigator.clipboard.writeText(certificate.verificationUrl);
      } else {
        const textArea = document.createElement("textarea");
        textArea.value = certificate.verificationUrl;
        textArea.style.position = "fixed";
        document.body.appendChild(textArea);
        textArea.focus();
        textArea.select();
        document.execCommand('copy');
        document.body.removeChild(textArea);
      }
      setToast("Verification URL copied to clipboard!");
    } catch (clipErr) {
      console.error("Clipboard error:", clipErr);
      alert(`Verification URL: ${certificate.verificationUrl}`);
      setToast("Verification URL displayed.");
    }
  };

  const handlePrint = () => {
    console.log("Print button clicked");
    if (!certificate) {
      setToast("No certificate selected to print.");
      return;
    }

    const printWindow = window.open('', '_blank');
    if (!printWindow) {
      alert("Popup blocked. Please allow popups to print the certificate.");
      setToast("Popup blocked. Please allow popups.");
      return;
    }

    const htmlContent = `<!DOCTYPE html>
<html>
<head>
  <title>Train Delay Certificate - ${certificate.id}</title>
  <style>
    body { font-family: Arial, sans-serif; margin: 40px; color: #002147; background: #fff; }
    .certificate-box { border: 3px solid #002147; padding: 30px; border-radius: 12px; max-width: 700px; margin: auto; position: relative; background: #fff; box-shadow: 0 4px 12px rgba(0,0,0,0.1); }
    .header { text-align: center; font-weight: bold; font-size: 18px; margin-bottom: 5px; }
    .title { text-align: center; font-size: 22px; font-weight: 900; color: #002147; margin-bottom: 20px; text-transform: uppercase; }
    .badge { position: absolute; top: 20px; right: 20px; background: #990000; color: #fff; padding: 4px 10px; font-size: 10px; font-weight: bold; border-radius: 4px; }
    .row { display: flex; justify-content: space-between; padding: 10px 0; border-bottom: 1px solid #eee; font-size: 14px; }
    .row span:first-child { color: #666; }
    .row span:last-child { font-weight: 600; color: #111; }
    .footer { margin-top: 30px; display: flex; justify-content: space-between; align-items: center; border-top: 1px solid #eee; padding-top: 15px; font-size: 12px; }
    @media print {
      body { margin: 0; background: #fff; }
      .certificate-box { border: 2px solid #002147; box-shadow: none; max-width: 100%; }
    }
  </style>
</head>
<body>
  <div class="certificate-box">
    <div class="badge">OFFICIAL</div>
    <div class="header">INDIAN RAILWAYS</div>
    <div class="title">Rail Delay Certificate</div>
    <p style="text-align:center; font-size: 12px; color: #666; margin-top: 0;">Certificate ID: ${certificate.id}</p>
    ${certificate.certificateCode && certificate.certificateCode !== certificate.id ? `<p style="text-align:center; font-size: 11px; color: #888;">Code: ${certificate.certificateCode}</p>` : ''}

    <div style="margin-top: 20px;">
      <div class="row"><span>Passenger Name</span><span>${certificate.passenger}</span></div>
      <div class="row"><span>Mode of Travel</span><span>${certificate.mode}</span></div>
      <div class="row"><span>From</span><span>${stationLabel(certificate.from)}</span></div>
      <div class="row"><span>To</span><span>${stationLabel(certificate.to)}</span></div>
      <div class="row"><span>Date of Journey</span><span>${certificate.date}</span></div>
      <div class="row"><span>Scheduled Arrival</span><span>${certificate.scheduled}</span></div>
      <div class="row"><span>Actual Arrival</span><span>${certificate.actual}</span></div>
      <div class="row"><span>Delay Duration</span><span style="color: #dc2626; font-weight: bold;">${certificate.delayLabel || certificate.delay}</span></div>
      ${certificate.delayMins !== undefined ? `<div class="row"><span>Delay (Minutes)</span><span style="color: #dc2626;">${certificate.delayMins} min</span></div>` : ''}
      ${certificate.backendStatus ? `<div class="row"><span>Status</span><span>${certificate.backendStatus}</span></div>` : ''}
    </div>

    <div style="margin-top: 25px; text-align: center;">
      <span style="background: #dcfce7; color: #166534; padding: 6px 14px; border-radius: 20px; font-size: 12px; font-weight: bold;">Official Delay Verified</span>
    </div>

    <div class="footer">
      <div>
        <p style="color: #666; margin:0;">Issued on: ${certificate.issuedOn}</p>
        ${certificate.verificationUrl ? `<p style="margin:4px 0 0 0; font-size: 10px; color: #002147;">Verify Online: ${certificate.verificationUrl}</p>` : ''}
      </div>
      <div style="text-align:right;">
        <strong style="color: #002147; font-size: 11px; text-transform: uppercase;">RailProof Authority</strong>
      </div>
    </div>
  </div>
  <script>
    window.onload = function() {
      setTimeout(function() {
        window.print();
      }, 400);
    };
  </script>
</body>
</html>`;

    printWindow.document.open();
    printWindow.document.write(htmlContent);
    printWindow.document.close();
    setToast("Print view opened successfully!");
  };

  const row = (label, value, valueClass = "text-slate-800") => (
    <div className="flex items-center justify-between py-2 border-b border-slate-100 last:border-0">
      <span className="text-xs text-slate-500">{label}</span>
      <span className={`text-sm font-semibold ${valueClass}`}>{value}</span>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-slate-50">
      <Sidebar active={active} onNavigate={onNavigate} />
      <main className="flex-1 px-10 py-10 max-w-lg">
        {toast && (
          <div className="mb-4 rounded-lg bg-emerald-50 border border-emerald-200 px-4 py-3 text-xs font-semibold text-emerald-800 flex items-center justify-between shadow-sm">
            <span>{toast}</span>
            <button onClick={() => setToast(null)} className="text-emerald-600 hover:text-emerald-800 font-bold ml-2">×</button>
          </div>
        )}
        <div className="flex items-start justify-between">
          <div>
            <h1 className="text-2xl font-bold text-[#002147]">Certificate Preview</h1>
            <p className="mt-1 text-sm text-slate-500">Your official delay certificate is ready!</p>
          </div>
          {certificate.pdfUrl ? (
            <a
              href={certificate.pdfUrl.startsWith("http") ? certificate.pdfUrl : `${API_BASE}${certificate.pdfUrl}`}
              target="_blank"
              rel="noopener noreferrer"
              className="flex items-center gap-2 rounded-lg bg-[#002147] px-4 py-2 text-xs font-semibold text-white hover:bg-[#001530]"
            >
              <Download size={14} /> Download PDF
            </a>
          ) : (
            <button className="flex items-center gap-2 rounded-lg bg-slate-300 px-4 py-2 text-xs font-semibold text-slate-500 cursor-not-allowed">
              <Download size={14} /> Download PDF
            </button>
          )}
        </div>

        <div className="mt-6 rounded-xl border-2 border-[#002147] bg-white p-6 shadow-md relative overflow-hidden">
          <div className="absolute top-0 right-0 bg-[#990000] text-white text-[10px] font-bold px-3 py-1 rounded-bl">
            OFFICIAL
          </div>

          <div className="flex items-center justify-center gap-2 text-[#002147] mb-1">
            <Train size={20} />
            <span className="font-extrabold text-base tracking-wider">INDIAN RAILWAYS</span>
          </div>
          <p className="text-center text-lg font-black text-[#002147] uppercase tracking-wide">RAIL DELAY CERTIFICATE</p>
          <p className="text-center text-xs text-slate-400 mt-0.5">Certificate ID: {certificate.id}</p>
          {certificate.certificateCode && certificate.certificateCode !== certificate.id && (
            <p className="text-center text-xs text-slate-400">Code: {certificate.certificateCode}</p>
          )}

          <div className="mt-5 border-t border-b border-slate-100 py-2">
            {row("Passenger Name", certificate.passenger)}
            {row("Mode of Travel", certificate.mode)}
            {row("From", stationLabel(certificate.from))}
            {row("To", stationLabel(certificate.to))}
            {row("Date of Journey", certificate.date)}
            {row("Scheduled Arrival", certificate.scheduled)}
            {row("Actual Arrival", certificate.actual)}
            {row("Delay Duration", certificate.delayLabel, "text-red-600 font-bold")}
            {certificate.delayMins !== undefined && (
              row("Delay (minutes)", `${certificate.delayMins} min`, "text-red-500")
            )}
            {certificate.backendStatus && (
              row("Status", certificate.backendStatus)
            )}
          </div>

          <div className="mt-4 flex justify-center">
            <span className="flex items-center gap-1.5 rounded-full bg-green-100 px-3 py-1 text-xs font-bold text-green-800">
              <ShieldCheck size={14} /> Official Delay Verified
            </span>
          </div>

          <div className="mt-6 flex items-center justify-between border-t border-slate-100 pt-4">
            <div className="flex h-16 w-16 items-center justify-center rounded border border-slate-200 bg-slate-50 text-slate-700">
              <QrCode size={38} />
            </div>
            <div className="text-right">
              <p className="text-[10px] text-slate-400 uppercase">Issued on</p>
              <p className="text-xs font-semibold text-slate-700">{certificate.issuedOn}</p>
              {certificate.verificationUrl && (
                <a
                  href={certificate.verificationUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="mt-1 block text-[10px] text-[#002147] underline"
                >
                  Verify Online
                </a>
              )}
              <p className="mt-2 text-[10px] text-[#002147] font-bold uppercase">RailProof Authority</p>
            </div>
          </div>
        </div>

        <div className="mt-4 flex gap-2">
          {certificate.pdfUrl ? (
            <a
              href={certificate.pdfUrl.startsWith("http") ? certificate.pdfUrl : `${API_BASE}${certificate.pdfUrl}`}
              target="_blank"
              rel="noopener noreferrer"
              className="flex flex-1 items-center justify-center gap-2 rounded-lg bg-[#002147] py-2.5 text-xs font-bold text-white hover:bg-[#001530]"
            >
              <Download size={14} /> Download
            </a>
          ) : (
            <button className="flex flex-1 items-center justify-center gap-2 rounded-lg bg-slate-200 py-2.5 text-xs font-bold text-slate-400 cursor-not-allowed">
              <Download size={14} /> Download
            </button>
          )}
          <button onClick={handleShare} className="flex flex-1 items-center justify-center gap-2 rounded-lg border border-slate-300 py-2.5 text-xs font-semibold text-slate-700 hover:bg-slate-100">
            <Share2 size={14} /> Share
          </button>
          <button onClick={handlePrint} className="flex flex-1 items-center justify-center gap-2 rounded-lg border border-slate-300 py-2.5 text-xs font-semibold text-slate-700 hover:bg-slate-100">
            <Printer size={14} /> Print
          </button>
        </div>
      </main>
    </div>
  );
}

// ---------- my certificates page ----------

function StatusPill({ status }) {
  return (
    <span className="inline-flex items-center gap-1 rounded-full bg-green-50 px-2.5 py-1 text-xs font-semibold text-green-700">
      <CheckCircle2 size={12} /> {status}
    </span>
  );
}

function CertificatesPage({
  active,
  onNavigate,
  certificates,
  loading,
  error,
  onRetry,
  onView,
}) {
  const [query, setQuery] = useState("");
  const filtered = certificates.filter((c) =>
    `${c.id} ${c.from} ${c.to} ${c.passenger}`.toLowerCase().includes(query.toLowerCase())
  );

  return (
    <div className="flex min-h-screen bg-slate-50">
      <Sidebar active={active} onNavigate={onNavigate} />
      <main className="flex-1 px-10 py-10">
        <h1 className="text-2xl font-bold text-[#002147]">My Certificates</h1>
        <p className="mt-1 text-sm text-slate-500">View and manage your generated railway certificates</p>

        <div className="mt-6 flex items-center gap-3">
          <div className="relative flex-1 max-w-sm">
            <Search size={15} className="absolute left-3 top-3 text-slate-400" />
            <input
              className={inputClass + " pl-9"}
              placeholder="Search certificates..."
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
          </div>
          <div className="relative">
            <select className={inputClass + " appearance-none pr-8 w-40"}>
              <option>All Status</option>
              <option>Verified</option>
            </select>
            <ChevronDown size={15} className="pointer-events-none absolute right-3 top-3 text-slate-400" />
          </div>
        </div>

        {error && (
          <div className="mt-5 rounded-xl border border-red-200 bg-red-50 px-5 py-6 text-center">
            <XCircle size={28} className="mx-auto text-red-500" />
            <p className="mt-2 text-sm font-semibold text-red-700">Unable to load certificates</p>
            <p className="mt-1 text-sm text-red-600">{error}</p>
            <button onClick={onRetry} className="mt-4 rounded-lg bg-[#002147] px-4 py-2 text-xs font-bold text-white hover:bg-[#001530]">
              Try again
            </button>
          </div>
        )}

        {!error && loading && (
          <div className="mt-5 flex min-h-48 items-center justify-center rounded-xl border border-slate-200 bg-white text-sm text-slate-500 shadow-sm">
            <Loader2 size={18} className="mr-2 animate-spin" /> Loading certificates…
          </div>
        )}

        {!error && !loading && certificates.length === 0 && (
          <div className="mt-5 rounded-xl border border-dashed border-slate-300 bg-white px-5 py-10 text-center shadow-sm">
            <FileText size={32} className="mx-auto text-slate-300" />
            <p className="mt-3 text-sm font-semibold text-[#002147]">No certificates have been issued yet</p>
            <p className="mt-1 text-sm text-slate-500">Verify an eligible train delay to create your first certificate.</p>
            <button onClick={() => onNavigate("generate")} className="mt-4 rounded-lg bg-[#FFC72C] px-4 py-2 text-xs font-bold text-[#002147] hover:bg-[#f0b820]">
              Generate a certificate
            </button>
          </div>
        )}

        {!error && !loading && certificates.length > 0 && (
          <div className="mt-5 overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-slate-200 bg-slate-50 text-left text-xs font-bold text-slate-500 uppercase tracking-wider">
                  <th className="px-5 py-3.5">Certificate ID</th>
                  <th className="px-5 py-3.5">Passenger</th>
                  <th className="px-5 py-3.5">From → To</th>
                  <th className="px-5 py-3.5">Delay</th>
                  <th className="px-5 py-3.5">Date</th>
                  <th className="px-5 py-3.5">Status</th>
                  <th className="px-5 py-3.5">Action</th>
                </tr>
              </thead>
              <tbody>
                {filtered.map((c) => (
                  <tr key={c.id} className="border-b border-slate-100 last:border-0 hover:bg-slate-50/80 transition-colors">
                    <td className="px-5 py-3.5 font-bold text-[#002147]">{c.id}</td>
                    <td className="px-5 py-3.5 text-slate-700 font-medium">{c.passenger}</td>
                    <td className="px-5 py-3.5 text-slate-600">{stationLabel(c.from)} → {stationLabel(c.to)}</td>
                    <td className="px-5 py-3.5 text-red-600 font-bold">{c.delay}</td>
                    <td className="px-5 py-3.5 text-slate-600">{c.date}</td>
                    <td className="px-5 py-3.5"><StatusPill status={c.status} /></td>
                    <td className="px-5 py-3.5">
                      <div className="flex items-center gap-3 text-slate-400">
                        <Eye size={16} className="cursor-pointer hover:text-[#002147] transition-colors" onClick={() => onView(c)} />
                        {c.pdfUrl ? (
                          <a href={c.pdfUrl.startsWith("http") ? c.pdfUrl : `${API_BASE}${c.pdfUrl}`} target="_blank" rel="noopener noreferrer" className="hover:text-[#002147] transition-colors">
                            <Download size={16} />
                          </a>
                        ) : <Download size={16} className="opacity-30 cursor-not-allowed" />}
                      </div>
                    </td>
                  </tr>
                ))}
                {filtered.length === 0 && (
                  <tr>
                    <td colSpan={7} className="px-5 py-8 text-center text-slate-400 text-sm">No certificates match your search.</td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        )}
      </main>
    </div>
  );
}

// ---------- verify certificate page ----------

function VerifyPage({ active, onNavigate }) {
  const [code, setCode] = useState("");
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);

  const handleVerify = async () => {
    const trimmed = code.trim();
    if (!trimmed) {
      setError("Please enter a certificate code.");
      return;
    }
    setLoading(true);
    setResult(null);
    setError(null);
    try {
      // Try GET /api/verify/{certificate_code} first
      const data = await apiGet(`/api/verify/${encodeURIComponent(trimmed)}`);
      setResult(data);
    } catch (err) {
      if (err instanceof ApiError && err.status === 404) {
        setResult({ valid: false, message: errorMessage(err.payload, "Certificate not found.") });
      } else if (err instanceof ApiError && err.status === 405) {
        try {
          const data = await apiPost("/api/verify", { certificate_code: trimmed });
          setResult(data);
        } catch (fallbackError) {
          setError(fallbackError.message || "Verification failed. Please check the certificate code.");
        }
      } else {
        setError(err.message || "Verification failed. Please check the certificate code.");
      }
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex min-h-screen bg-slate-50">
      <Sidebar active={active} onNavigate={onNavigate} />
      <main className="flex-1 px-10 py-10 max-w-lg">
        <h1 className="text-2xl font-bold text-[#002147]">Verify Certificate</h1>
        <p className="mt-1 text-sm text-slate-500">Enter a certificate code to check its authenticity</p>

        <div className="mt-6 rounded-xl border border-slate-200 bg-white p-6 shadow-sm space-y-4">
          <Field label="Certificate Code">
            <input
              className={inputClass}
              placeholder="e.g. TDC-2026-000001"
              value={code}
              onChange={(e) => { setCode(e.target.value); setError(null); setResult(null); }}
              onKeyDown={(e) => e.key === "Enter" && handleVerify()}
            />
          </Field>

          <button
            onClick={handleVerify}
            disabled={loading}
            className="flex w-full items-center justify-center gap-2 rounded-lg bg-[#002147] text-white font-bold py-3 hover:bg-[#001530] shadow transition-all disabled:opacity-60"
          >
            {loading ? (
              <><Loader2 size={16} className="animate-spin" /> Verifying…</>
            ) : (
              <><ShieldCheck size={16} /> Verify Certificate</>
            )}
          </button>

          <ErrorBanner message={error} onDismiss={() => setError(null)} />

          {result && (
            <div className={`rounded-lg border px-5 py-4 space-y-3 ${result.valid ? "bg-green-50 border-green-200" : "bg-red-50 border-red-200"}`}>
              <div className="flex items-center gap-2">
                {result.valid ? (
                  <ShieldCheck size={22} className="text-green-600" />
                ) : (
                  <XCircle size={22} className="text-red-500" />
                )}
                <span className={`text-base font-bold ${result.valid ? "text-green-700" : "text-red-700"}`}>
                  {result.valid ? "Certificate Valid ✓" : "Certificate Invalid ✗"}
                </span>
              </div>
              <p className="text-sm text-slate-600">{result.message}</p>
              {result.certificate_id && (
                <div className="text-xs space-y-1 text-slate-700 border-t border-slate-200 pt-3">
                  <div className="flex justify-between"><span className="text-slate-500">Certificate ID</span><span className="font-semibold">{result.certificate_id}</span></div>
                  {result.transport_number && <div className="flex justify-between"><span className="text-slate-500">Train No.</span><span className="font-semibold">{result.transport_number}</span></div>}
                  {result.source && <div className="flex justify-between"><span className="text-slate-500">From</span><span className="font-semibold">{result.source}</span></div>}
                  {result.destination && <div className="flex justify-between"><span className="text-slate-500">To</span><span className="font-semibold">{result.destination}</span></div>}
                  {result.delay_minutes !== undefined && result.delay_minutes !== null && (
                    <div className="flex justify-between"><span className="text-slate-500">Delay</span><span className="font-semibold text-red-600">{result.delay_minutes} minutes</span></div>
                  )}
                  {result.status && <div className="flex justify-between"><span className="text-slate-500">Status</span><span className="font-semibold">{result.status}</span></div>}
                </div>
              )}
            </div>
          )}
        </div>
      </main>
    </div>
  );
}

// ---------- main application controller ----------

export default function App() {
  const [activeTab, setActiveTab] = useState("dashboard");
  const [certificates, setCertificates] = useState([]);
  const [certificatesLoading, setCertificatesLoading] = useState(true);
  const [certificatesError, setCertificatesError] = useState(null);
  const [selectedCert, setSelectedCert] = useState(null);

  const mapCertificates = useCallback((data) => {
    if (!Array.isArray(data)) throw new Error("Unexpected certificate response shape.");
    return data.map((c) => ({
      id: c.certificate_id,
      passenger: c.passenger_name || "Valued Passenger",
      from: c.source,
      to: c.destination,
      delay: `${c.delay_minutes}m`,
      delayLabel: formatDuration(c.delay_minutes),
      delayMins: c.delay_minutes,
      date: c.journey_date,
      issuedOn: new Date(c.issued_at).toLocaleString(),
      status: "Verified",
      pdfUrl: c.pdf_url,
      verificationUrl: c.verification_url || `${API_BASE}/api/verify/${c.certificate_id}`,
    }));
  }, []);

  const refreshCertificates = useCallback(async () => {
    setCertificatesLoading(true);
    setCertificatesError(null);
    try {
      setCertificates(mapCertificates(await apiGet("/api/certificates")));
    } catch (err) {
      setCertificatesError(err.message || "Failed to load certificates.");
    } finally {
      setCertificatesLoading(false);
    }
  }, [mapCertificates]);

  const [form, setForm] = useState({
    passenger: "",
    email: "",
    mode: "Train",
    from: "HWH",
    to: "SDAH",
    date: new Date().toISOString().split("T")[0],
    trainNumber: "",
    scheduled: "",
    actual: "",
  });

  useEffect(() => {
    if (activeTab !== "dashboard" && activeTab !== "certificates") return undefined;

    const refreshTimer = window.setTimeout(() => {
      void refreshCertificates();
    }, 0);
    return () => window.clearTimeout(refreshTimer);
  }, [activeTab, refreshCertificates]);

  const [loading, setLoading] = useState(false);
  const [generateError, setGenerateError] = useState(null);
  const [delayCheckResult, setDelayCheckResult] = useState(null);

  const handleGenerate = async () => {
    if (!form.passenger.trim()) {
      setGenerateError("Passenger name is required.");
      return;
    }
    if (!form.trainNumber.trim()) {
      setGenerateError("Train number is required.");
      return;
    }
    if (!form.scheduled || !form.actual) {
      setGenerateError("Scheduled and actual arrival times are required.");
      return;
    }
    if (!form.date) {
      setGenerateError("Date of journey is required.");
      return;
    }

    setLoading(true);
    setGenerateError(null);
    setDelayCheckResult(null);

    try {
      // Step 1: Verify delay with backend
      const delayReq = {
        transport_type: "train",
        transport_number: form.trainNumber.trim(),
        source: form.from,
        destination: form.to,
        journey_date: form.date,
        scheduled_arrival: form.scheduled,
        actual_arrival: form.actual,
      };

      const delayData = await apiPost("/api/check-delay", delayReq);
      setDelayCheckResult(delayData);

      const delay_id = delayData.delay_id ?? delayData.id;
      if (!delay_id) {
        throw new Error("Backend did not return a delay ID. Cannot issue certificate.");
      }
      if (delayData.status !== "verified" || delayData.delay_minutes < 10) {
        throw new Error("The verified RailRadar delay is below the 10-minute certificate eligibility threshold.");
      }

      // Step 2: Issue certificate
      const certReq = {
        delay_id,
        passenger_name: form.passenger.trim(),
        passenger_email: form.email.trim() || undefined,
      };

      const certData = await apiPost("/api/certificates", certReq);

      const delayLabel = formatDuration(delayData.delay_minutes);
      const issuedDate = certData.issued_at
        ? new Date(certData.issued_at).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" })
        : new Date().toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });

      const newCert = {
        id: certData.certificate_id,
        certificateCode: certData.certificate_code,
        passenger: form.passenger.trim(),
        mode: "Train",
        from: certData.source || form.from,
        to: certData.destination || form.to,
        date: certData.journey_date || form.date,
        scheduled: certData.scheduled_arrival || form.scheduled,
        actual: certData.actual_arrival || form.actual,
        delay: `${delayData.delay_minutes}m`,
        delayLabel,
        delayMins: certData.delay_minutes ?? delayData.delay_minutes,
        issuedOn: issuedDate,
        status: "Verified",
        backendStatus: delayData.status,
        pdfUrl: certData.pdf_url,
        verificationUrl: certData.verification_url,
      };

      setCertificates((prev) => [newCert, ...prev]);
      setSelectedCert(newCert);
      setActiveTab("preview");
      void refreshCertificates();

    } catch (err) {
      setGenerateError(err.message || "Failed to generate certificate. Please try again.");
    } finally {
      setLoading(false);
    }
  };

  const handleViewCertificate = (cert) => {
    setSelectedCert(cert);
    setActiveTab("preview");
  };

  const stats = {
    certificates: certificates.length,
    stations: new Set(
      certificates.flatMap((certificate) => [certificate.from, certificate.to])
    ).size,
    verifiedPercent: certificates.length > 0
      ? Math.round((certificates.filter((c) => c.status.toLowerCase() === "verified").length / certificates.length) * 100)
      : 0,
  };

  return (
    <div className="min-h-screen bg-slate-50 font-sans">
      {activeTab === "dashboard" && (
        <LandingPage onNavigate={setActiveTab} stats={stats} />
      )}
      {activeTab === "generate" && (
        <GeneratePage
          active={activeTab}
          onNavigate={setActiveTab}
          form={form}
          setForm={setForm}
          onGenerate={handleGenerate}
          loading={loading}
          error={generateError}
          onDismissError={() => setGenerateError(null)}
          delayCheckResult={delayCheckResult}
        />
      )}
      {activeTab === "preview" && (
        <CertificatePreviewPage
          active={activeTab}
          onNavigate={setActiveTab}
          certificate={selectedCert}
        />
      )}
      {activeTab === "certificates" && (
        <CertificatesPage
          active={activeTab}
          onNavigate={setActiveTab}
          certificates={certificates}
          loading={certificatesLoading}
          error={certificatesError}
          onRetry={refreshCertificates}
          onView={handleViewCertificate}
        />
      )}
      {activeTab === "verify" && (
        <VerifyPage active={activeTab} onNavigate={setActiveTab} />
      )}
      {(activeTab === "stations" || activeTab === "profile") && (
        <div className="flex min-h-screen bg-slate-50">
          <Sidebar active={activeTab} onNavigate={setActiveTab} />
          <main className="flex-1 flex flex-col items-center justify-center text-slate-500 text-sm">
            <p className="font-semibold text-[#002147] text-lg uppercase tracking-wide">{activeTab} Section</p>
            <p className="mt-1">This module is part of the Indian Railways extension setup.</p>
            <button onClick={() => setActiveTab("dashboard")} className="mt-4 px-4 py-2 bg-[#FFC72C] text-[#002147] font-bold rounded-lg text-xs">
              Return to Dashboard
            </button>
          </main>
        </div>
      )}
    </div>
  );
}