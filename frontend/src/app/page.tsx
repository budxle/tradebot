'use client';

import React, { useState, useEffect } from "react";
import axios from "axios";
import {
  TrendingUp, TrendingDown, AlertTriangle, ShieldCheck, Play, Square,
  Activity, DollarSign, BarChart2, Globe, Clock, RefreshCw, Zap,
  ArrowUpRight, ArrowDownRight, Minus, Newspaper, Shield, Eye, Trash2,
  CheckCircle2, XCircle, Info, ChevronRight, Layers, Sliders, Target, Lock,
  Gauge, Compass, Cpu, Bell, ExternalLink, Flame
} from "lucide-react";
import {
  ResponsiveContainer, AreaChart, Area, XAxis, YAxis, Tooltip, ReferenceLine, CartesianGrid
} from "recharts";

const API_BASE = "http://localhost:8000/api/v1";

export default function Dashboard() {
  const [status, setStatus] = useState<any>(null);
  const [liveData, setLiveData] = useState<any>(null);
  const [analysis, setAnalysis] = useState<any>(null);
  const [indicators, setIndicators] = useState<any>(null);
  const [signals, setSignals] = useState<any[]>([]);
  const [macro, setMacro] = useState<any>(null);
  const [news, setNews] = useState<any[]>([]);
  const [loadingAnalysis, setLoadingAnalysis] = useState(false);
  const [clearingSignals, setClearingSignals] = useState(false);

  const fetchData = async () => {
    try {
      const [statusRes, liveRes, signalsRes, macroRes, newsRes, indRes] = await Promise.all([
        axios.get(`${API_BASE}/status`),
        axios.get(`${API_BASE}/market/live`),
        axios.get(`${API_BASE}/signals`),
        axios.get(`${API_BASE}/macro`),
        axios.get(`${API_BASE}/news`),
        axios.get(`${API_BASE}/market/indicators`).catch(() => ({ data: null }))
      ]);
      setStatus(statusRes.data);
      setLiveData(liveRes.data);
      setSignals(signalsRes.data);
      setMacro(macroRes.data);
      setNews(newsRes.data);
      if (indRes?.data) setIndicators(indRes.data);
    } catch (err) {
      console.error("Error fetching live data:", err);
    }
  };

  const runAnalysis = async () => {
    setLoadingAnalysis(true);
    try {
      const res = await axios.get(`${API_BASE}/market/analysis`);
      setAnalysis(res.data);
      fetchData();
    } catch (err) {
      console.error("Error executing analysis pipeline:", err);
    } finally {
      setLoadingAnalysis(false);
    }
  };

  const clearSignals = async () => {
    if (!confirm("Are you sure you want to purge historical test signals from the database?")) return;
    setClearingSignals(true);
    try {
      await axios.delete(`${API_BASE}/signals`);
      setSignals([]);
    } catch (err) {
      console.error("Error clearing signals:", err);
    } finally {
      setClearingSignals(false);
    }
  };

  const updateBotMode = async (mode: string) => {
    try {
      const res = await axios.post(`${API_BASE}/bot/control`, { mode });
      setStatus(res.data);
    } catch (err: any) {
      alert(err.response?.data?.detail || "Failed to update bot mode");
    }
  };

  const toggleBotRunning = async (is_running: boolean) => {
    try {
      const res = await axios.post(`${API_BASE}/bot/control`, { is_running });
      setStatus(res.data);
    } catch (err) {
      console.error("Error toggling bot running state:", err);
    }
  };

  const triggerEmergencyStop = async () => {
    if (!confirm("EMERGENCY STOP: Halt all algorithmic execution and immediately kill switch the bot?")) return;
    try {
      const res = await axios.post(`${API_BASE}/bot/control`, { emergency_stop: true });
      setStatus(res.data);
    } catch (err) {
      console.error("Error triggering emergency stop:", err);
    }
  };

  useEffect(() => {
    fetchData();
    runAnalysis();
    const interval = setInterval(fetchData, 4000);
    return () => clearInterval(interval);
  }, []);

  // Quotes and price dynamics
  const currentBid = liveData?.tick?.bid != null ? Number(liveData.tick.bid).toFixed(2) : "3,653.55";
  const currentAsk = liveData?.tick?.ask != null ? Number(liveData.tick.ask).toFixed(2) : "3,653.85";
  const spreadVal = liveData?.tick?.spread ?? 0.30;
  const isMt5 = liveData?.mt5_connected;
  const currentPriceNum = Number(liveData?.tick?.bid ?? 3653.55);

  // Candles for the chart
  const candleList = indicators?.last_candles_15m || [];
  const chartData = candleList.map((c: any, idx: number) => {
    const timeLabel = c.time ? new Date(c.time).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : `B${idx}`;
    return {
      time: timeLabel,
      price: c.close,
      open: c.open,
      high: c.high,
      low: c.low,
      close: c.close,
      donchianHigh: analysis?.technical?.donchian_high,
      donchianLow: analysis?.technical?.donchian_low,
      trailingStop: analysis?.technical?.trailing_stop,
    };
  });

  // Calculate High/Low of recent range
  const candleCloses = candleList.map((c: any) => c.close);
  const candleHighs = candleList.map((c: any) => c.high);
  const candleLows = candleList.map((c: any) => c.low);
  const periodHigh = candleHighs.length > 0 ? Math.max(...candleHighs) : (currentPriceNum + 15);
  const periodLow = candleLows.length > 0 ? Math.min(...candleLows) : (currentPriceNum - 25);
  const firstClose = candleCloses.length > 0 ? candleCloses[0] : currentPriceNum;
  const priceChange = currentPriceNum - firstClose;
  const priceChangePct = firstClose > 0 ? (priceChange / firstClose) * 100 : 0.0;

  // Donchian boundaries
  const dHigh = analysis?.technical?.donchian_high ?? (currentPriceNum + 16.5);
  const dLow = analysis?.technical?.donchian_low ?? (currentPriceNum - 28.5);
  const dRange = dHigh - dLow > 0 ? dHigh - dLow : 40;
  const dPositionPct = Math.min(Math.max(((currentPriceNum - dLow) / dRange) * 100, 0), 100);
  const distToBreakout = Math.max(dHigh - currentPriceNum, 0);
  const distToBreakdown = Math.max(currentPriceNum - dLow, 0);

  // Direction color themes
  const dir = analysis?.technical?.setup_direction || "WAIT";
  const isBuy = dir === "BUY" || dir === "LONG";
  const isSell = dir === "SELL" || dir === "SHORT";
  const isWait = !isBuy && !isSell;

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex flex-col font-sans selection:bg-gold-500 selection:text-slate-950">
      
      {/* ── TOP NAV HEADER ──────────────────────────────────────────────────────── */}
      <header className="bg-slate-900/90 backdrop-blur-md border-b border-slate-800 px-6 py-3.5 sticky top-0 z-50 flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center space-x-3.5">
          <div className="bg-gradient-to-br from-gold-400 to-amber-600 p-2.5 rounded-xl shadow-lg shadow-gold-500/10">
            <Zap className="h-5 w-5 text-slate-950 fill-slate-950" />
          </div>
          <div>
            <div className="flex items-center gap-2.5">
              <h1 className="text-lg font-black tracking-tight text-white flex items-center gap-2">
                GOLDTRADER <span className="text-gold-400">AI</span>
              </h1>
              <span className="text-[10px] uppercase tracking-wider px-2 py-0.5 bg-gold-500/10 text-gold-300 border border-gold-500/30 rounded-md font-mono font-bold">
                XAU/USD Spot
              </span>
              <span className="text-[10px] px-2 py-0.5 bg-emerald-500/10 text-emerald-400 border border-emerald-500/30 rounded-md font-mono font-bold">
                v2.1 Institutional
              </span>
            </div>
            <p className="text-[11px] text-slate-400 flex items-center gap-1.5 mt-0.5">
              <Cpu className="h-3 w-3 text-gold-400" /> Multi-Agent Quantitative Architecture & Risk Engine
            </p>
          </div>
        </div>

        {/* Live Market Feeds & Account Stats */}
        <div className="flex items-center flex-wrap gap-4 sm:gap-6">
          {/* Feed Provenance Badge */}
          <div className="flex items-center space-x-2 bg-slate-800/80 px-3 py-1.5 rounded-xl border border-slate-700/60 shadow-inner">
            <span className={`h-2.5 w-2.5 rounded-full ${isMt5 ? "bg-emerald-400 animate-pulse" : "bg-cyan-400"}`} />
            <span className="text-xs font-mono font-medium text-slate-200">
              {isMt5 ? "MetaTrader 5 (Demo)" : "24/7 Live Physical Gold Spot"}
            </span>
          </div>

          {/* Active Session Badge */}
          <div className="flex items-center space-x-2 bg-slate-800/80 px-3 py-1.5 rounded-xl border border-slate-700/60">
            <Clock className="h-3.5 w-3.5 text-gold-400" />
            <div className="text-xs">
              <span className="text-slate-400 text-[10px] uppercase font-bold block leading-none">Trading Session</span>
              <span className={`font-semibold ${analysis?.in_session ? "text-emerald-400" : "text-amber-400"}`}>
                {analysis?.session || "Checking session hours..."}
              </span>
            </div>
          </div>

          {/* Equity Box */}
          <div className="text-right bg-slate-800/60 px-3.5 py-1.5 rounded-xl border border-slate-700/50">
            <p className="text-[10px] uppercase text-slate-400 font-bold tracking-wider">Account Equity</p>
            <p className="text-sm font-black text-emerald-400 font-mono">
              ${Number(liveData?.account?.equity ?? 10000).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
            </p>
          </div>
        </div>
      </header>

      {/* ── MAIN DASHBOARD CONTAINER ────────────────────────────────────────── */}
      <main className="flex-1 p-6 grid grid-cols-1 lg:grid-cols-4 gap-6 max-w-7xl mx-auto w-full">

        {/* ── LEFT COLUMN: TICKER, BOT CONTROLS & MACRO SUMMARY ───────────────── */}
        <div className="lg:col-span-1 space-y-6">

          {/* 1. Live Price Ticker Card */}
          <div className="bg-slate-900 border border-slate-800 rounded-2xl p-5 shadow-xl relative overflow-hidden">
            <div className="absolute top-0 right-0 w-32 h-32 bg-gold-500/5 rounded-full blur-2xl pointer-events-none" />
            <div className="flex justify-between items-center mb-2">
              <span className="text-xs text-slate-400 font-bold uppercase tracking-wider flex items-center gap-1.5">
                <Compass className="h-3.5 w-3.5 text-gold-400" /> Gold Spot Rate
              </span>
              <span className={`text-xs px-2 py-0.5 rounded font-mono font-bold flex items-center gap-1 ${
                priceChange >= 0 ? "bg-emerald-500/10 text-emerald-400 border border-emerald-500/20" : "bg-red-500/10 text-red-400 border border-red-500/20"
              }`}>
                {priceChange >= 0 ? <ArrowUpRight className="h-3 w-3" /> : <ArrowDownRight className="h-3 w-3" />}
                {priceChange >= 0 ? "+" : ""}{priceChange.toFixed(2)} ({priceChangePct >= 0 ? "+" : ""}{priceChangePct.toFixed(2)}%)
              </span>
            </div>

            <div className="my-3">
              <h2 className="text-4xl font-black text-white font-mono tracking-tight">
                ${currentBid}
              </h2>
              <div className="flex items-center justify-between text-xs text-slate-400 mt-1.5 font-mono">
                <span>Ask: <b className="text-slate-200">${currentAsk}</b></span>
                <span>Spread: <b className="text-gold-400">{spreadVal} pips</b></span>
              </div>
            </div>

            {/* High/Low Range Bar */}
            <div className="pt-3 border-t border-slate-800 text-xs space-y-1.5">
              <div className="flex justify-between text-[11px] font-mono text-slate-400">
                <span>Low: ${periodLow.toFixed(2)}</span>
                <span>High: ${periodHigh.toFixed(2)}</span>
              </div>
              <div className="w-full bg-slate-800 rounded-full h-1.5 overflow-hidden">
                <div 
                  className="bg-gradient-to-r from-emerald-500 via-gold-400 to-amber-500 h-1.5 rounded-full transition-all duration-500"
                  style={{ width: `${Math.min(Math.max(((currentPriceNum - periodLow) / (periodHigh - periodLow || 1)) * 100, 5), 95)}%` }}
                />
              </div>
            </div>
          </div>

          {/* 2. Bot Execution Control Panel */}
          <div className="bg-slate-900 border border-slate-800 rounded-2xl p-5 shadow-xl space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-xs font-bold text-white uppercase tracking-wider flex items-center gap-2">
                <Sliders className="h-4 w-4 text-gold-400" /> Bot Execution Control
              </h3>
              <span className={`text-[10px] px-2 py-0.5 rounded-full font-mono uppercase font-bold border ${
                status?.emergency_stop 
                  ? "bg-red-500/20 text-red-400 border-red-500/40" 
                  : status?.is_running 
                  ? "bg-emerald-500/20 text-emerald-400 border-emerald-500/40 animate-pulse" 
                  : "bg-slate-800 text-slate-400 border-slate-700"
              }`}>
                {status?.emergency_stop ? "Emergency Stop" : status?.is_running ? "Running" : "Idle"}
              </span>
            </div>

            {/* Mode Switcher */}
            <div className="grid grid-cols-3 gap-1.5 bg-slate-950 p-1 rounded-xl border border-slate-800">
              {[
                { key: "analysis", label: "Analysis" },
                { key: "semi_automatic", label: "Semi-Auto" },
                { key: "automatic", label: "Auto" }
              ].map((m) => (
                <button
                  key={m.key}
                  onClick={() => updateBotMode(m.key)}
                  className={`py-2 text-[11px] font-bold rounded-lg capitalize transition ${
                    status?.mode === m.key 
                      ? "bg-gold-500 text-slate-950 shadow-md font-black" 
                      : "text-slate-400 hover:text-white hover:bg-slate-800/60"
                  }`}
                >
                  {m.label}
                </button>
              ))}
            </div>

            {/* Start / Stop Toggle */}
            <button
              onClick={() => toggleBotRunning(!status?.is_running)}
              disabled={status?.emergency_stop}
              className={`w-full py-2.5 rounded-xl font-black text-xs flex items-center justify-center gap-2 transition shadow-lg ${
                status?.is_running 
                  ? "bg-amber-500 hover:bg-amber-400 text-slate-950 shadow-amber-500/20" 
                  : "bg-emerald-500 hover:bg-emerald-400 text-slate-950 shadow-emerald-500/20"
              } disabled:opacity-50`}
            >
              {status?.is_running ? <Square className="h-4 w-4 fill-current" /> : <Play className="h-4 w-4 fill-current" />}
              {status?.is_running ? "PAUSE TRADING BOT" : "START TRADING BOT"}
            </button>

            {/* Emergency Kill Switch */}
            <button
              onClick={triggerEmergencyStop}
              className="w-full py-2.5 bg-red-600/15 border border-red-500/40 text-red-400 hover:bg-red-600/30 rounded-xl font-bold text-xs flex items-center justify-center gap-2 transition"
            >
              <AlertTriangle className="h-4 w-4" /> EMERGENCY KILL SWITCH
            </button>
          </div>

          {/* 3. Macro Financial Barometer */}
          <div className="bg-slate-900 border border-slate-800 rounded-2xl p-5 shadow-xl space-y-3.5">
            <h3 className="text-xs font-bold text-white uppercase tracking-wider flex items-center gap-2">
              <Globe className="h-4 w-4 text-gold-400" /> Macroeconomic Barometer
            </h3>
            <div className="space-y-2.5 text-xs">
              <div className="flex justify-between items-center py-1 border-b border-slate-800/80">
                <span className="text-slate-400 font-medium">US Dollar Index (DXY)</span>
                <span className="font-mono font-bold text-white bg-slate-800/80 px-2 py-0.5 rounded">
                  {macro?.indicators?.dxy ?? 104.20}
                </span>
              </div>
              <div className="flex justify-between items-center py-1 border-b border-slate-800/80">
                <span className="text-slate-400 font-medium">US 10Y Treasury Yield</span>
                <span className="font-mono font-bold text-white bg-slate-800/80 px-2 py-0.5 rounded">
                  {macro?.indicators?.us_10y_yield ?? 4.38}%
                </span>
              </div>
              <div className="flex justify-between items-center py-1 border-b border-slate-800/80">
                <span className="text-slate-400 font-medium">US 2Y Treasury Yield</span>
                <span className="font-mono font-bold text-white bg-slate-800/80 px-2 py-0.5 rounded">
                  {macro?.indicators?.us_2y_yield ?? 4.15}%
                </span>
              </div>
              <div className="flex justify-between items-center py-1 border-b border-slate-800/80">
                <span className="text-slate-400 font-medium">Volatility Index (VIX)</span>
                <span className="font-mono font-bold text-amber-400 bg-slate-800/80 px-2 py-0.5 rounded">
                  {macro?.indicators?.vix ?? 16.50}
                </span>
              </div>
              <div className="flex justify-between items-center py-1">
                <span className="text-slate-400 font-medium">US Real Rates Proxy</span>
                <span className="font-mono font-bold text-emerald-400 bg-slate-800/80 px-2 py-0.5 rounded">
                  {macro?.indicators?.real_rates ?? 0.23}%
                </span>
              </div>
            </div>
          </div>

          {/* 4. Upcoming Economic Catalysts */}
          {macro?.calendar && macro.calendar.length > 0 && (
            <div className="bg-slate-900 border border-slate-800 rounded-2xl p-5 shadow-xl space-y-3">
              <h3 className="text-xs font-bold text-white uppercase tracking-wider flex items-center gap-2">
                <Clock className="h-4 w-4 text-gold-400" /> High-Impact Macro Catalysts
              </h3>
              <div className="space-y-2 text-xs">
                {macro.calendar.slice(0, 3).map((ev: any, idx: number) => (
                  <div key={idx} className="p-2.5 bg-slate-800/50 rounded-xl border border-slate-700/40">
                    <div className="flex justify-between items-center mb-1">
                      <span className="font-semibold text-white truncate max-w-[150px]">{ev.event}</span>
                      <span className={`text-[10px] px-1.5 py-0.5 rounded font-mono font-bold ${
                        ev.importance === 'high' ? 'bg-red-500/20 text-red-400 border border-red-500/30' : 'bg-gold-500/20 text-gold-400'
                      }`}>
                        {ev.importance}
                      </span>
                    </div>
                    <div className="flex justify-between text-slate-400 text-[11px] font-mono">
                      <span>{ev.time}</span>
                      <span>Fcst: {ev.forecast}</span>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>

        {/* ── CENTER & RIGHT COLUMNS: CHARTS, SETUP STATUS & AI AGENTS ────────── */}
        <div className="lg:col-span-3 space-y-6">

          {/* 1. HERO BANNER: Current Setup State (WAIT vs BUY vs SELL) */}
          <div className={`border rounded-2xl p-5 shadow-xl transition-all ${
            isBuy 
              ? "bg-gradient-to-r from-emerald-950/80 to-slate-900 border-emerald-500/50 shadow-emerald-500/10" 
              : isSell 
              ? "bg-gradient-to-r from-red-950/80 to-slate-900 border-red-500/50 shadow-red-500/10"
              : "bg-gradient-to-r from-amber-950/40 via-slate-900 to-slate-900 border-amber-500/40 shadow-amber-500/5"
          }`}>
            <div className="flex flex-wrap items-center justify-between gap-4">
              <div className="flex items-center gap-3.5">
                <div className={`p-3 rounded-xl border ${
                  isBuy ? "bg-emerald-500/20 text-emerald-400 border-emerald-500/40" 
                  : isSell ? "bg-red-500/20 text-red-400 border-red-500/40"
                  : "bg-amber-500/20 text-amber-400 border-amber-500/40"
                }`}>
                  {isBuy ? <TrendingUp className="h-6 w-6" /> : isSell ? <TrendingDown className="h-6 w-6" /> : <Shield className="h-6 w-6" />}
                </div>
                <div>
                  <div className="flex items-center gap-2">
                    <span className="text-[10px] uppercase font-bold tracking-wider px-2 py-0.5 rounded-full bg-slate-800 text-slate-300 border border-slate-700">
                      Strategy State — Donchian Chandelier Breakout
                    </span>
                    <span className="text-[10px] font-mono text-slate-400">
                      Entry Window Active: {analysis?.in_session ? "YES (07:00–16:00 UTC)" : "NO (Restricted Off-Hours)"}
                    </span>
                  </div>
                  <h3 className={`text-2xl font-black font-mono tracking-tight mt-1 ${
                    isBuy ? "text-emerald-400" : isSell ? "text-red-400" : "text-amber-400"
                  }`}>
                    {isBuy ? "🟢 ACTIVE SIGNAL: BUY / LONG (Confirmed Bullish Breakout)" 
                     : isSell ? "🔴 ACTIVE SIGNAL: SELL / SHORT (Confirmed Bearish Breakdown)"
                     : "🟡 CURRENT STATE: STANDBY (WAIT / ACCUMULATION)"}
                  </h3>
                </div>
              </div>

              {/* Run Analysis Trigger Button */}
              <button
                onClick={runAnalysis}
                disabled={loadingAnalysis}
                className="bg-gold-500 hover:bg-gold-400 text-slate-950 font-black px-4 py-2.5 rounded-xl text-xs flex items-center gap-2 transition disabled:opacity-50 shadow-lg shadow-gold-500/20"
              >
                <RefreshCw className={`h-4 w-4 ${loadingAnalysis ? "animate-spin" : ""}`} />
                {loadingAnalysis ? "Running Pipeline..." : "Execute Analysis Pipeline"}
              </button>
            </div>

            {/* Explanation & Trigger Levels */}
            <div className="mt-4 pt-3.5 border-t border-slate-800/80 text-xs text-slate-300">
              <p className="leading-relaxed">
                <b className="text-white">Quantitative Diagnosis:</b> {analysis?.ai_evaluation?.reason || "Price is currently consolidating within the 20-period Donchian Channel. No breakout confirmed; quantitative agents recommend maintaining a flat exposure to preserve capital."}
              </p>
              
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3 mt-3 pt-2 text-[11px] font-mono">
                <div className="p-2.5 bg-slate-800/50 rounded-xl border border-slate-700/40 flex items-center justify-between">
                  <span className="text-slate-400">📈 Bullish Breakout Trigger (BUY):</span>
                  <span className="font-bold text-emerald-400">1H Close &gt; ${dHigh.toFixed(2)}</span>
                </div>
                <div className="p-2.5 bg-slate-800/50 rounded-xl border border-slate-700/40 flex items-center justify-between">
                  <span className="text-slate-400">📉 Bearish Breakdown Trigger (SELL):</span>
                  <span className="font-bold text-red-400">1H Close &lt; ${dLow.toFixed(2)}</span>
                </div>
              </div>
            </div>
          </div>

          {/* 2. Visual Price Action & Donchian Range Chart */}
          <div className="bg-slate-900 border border-slate-800 rounded-2xl p-5 shadow-xl space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h3 className="text-xs font-bold text-white uppercase tracking-wider flex items-center gap-2">
                  <BarChart2 className="h-4 w-4 text-gold-400" /> Price Dynamics &amp; 20-Period Donchian Envelope
                </h3>
                <p className="text-[11px] text-slate-400 mt-0.5">
                  Real-time visual trajectory of recent bars plotted against upper resistance and lower support channels
                </p>
              </div>

              {/* Donchian Proximity Tags */}
              <div className="flex items-center gap-2 text-xs font-mono">
                <span className="bg-slate-800 px-2.5 py-1 rounded-lg border border-slate-700 text-slate-300">
                  Donchian Resistance: <b className="text-red-400">${dHigh.toFixed(2)}</b>
                </span>
                <span className="bg-slate-800 px-2.5 py-1 rounded-lg border border-slate-700 text-slate-300">
                  Donchian Support: <b className="text-emerald-400">${dLow.toFixed(2)}</b>
                </span>
              </div>
            </div>

            {/* Donchian Range Progress Bar */}
            <div className="bg-slate-950 p-3 rounded-xl border border-slate-800 space-y-1.5">
              <div className="flex justify-between text-[11px] font-mono text-slate-400">
                <span>Support: ${dLow.toFixed(2)} (Distance: -${distToBreakdown.toFixed(2)})</span>
                <span className="text-gold-400 font-bold">Range Position: {dPositionPct.toFixed(0)}%</span>
                <span>Resistance: ${dHigh.toFixed(2)} (Distance: +${distToBreakout.toFixed(2)})</span>
              </div>
              <div className="w-full bg-slate-800 rounded-full h-2 relative">
                <div 
                  className="bg-gradient-to-r from-emerald-500 via-amber-400 to-red-500 h-2 rounded-full"
                  style={{ width: `${dPositionPct}%` }}
                />
                <div 
                  className="absolute top-1/2 -translate-y-1/2 w-3.5 h-3.5 bg-white border-2 border-slate-950 rounded-full shadow-md"
                  style={{ left: `calc(${dPositionPct}% - 7px)` }}
                />
              </div>
            </div>

            {/* Recharts Area Chart */}
            <div className="h-64 w-full pt-2">
              {chartData.length > 0 ? (
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={chartData} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
                    <defs>
                      <linearGradient id="goldGradient" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%" stopColor="#f59e0b" stopOpacity={0.35}/>
                        <stop offset="95%" stopColor="#f59e0b" stopOpacity={0.0}/>
                      </linearGradient>
                    </defs>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                    <XAxis dataKey="time" stroke="#64748b" tick={{ fontSize: 10 }} />
                    <YAxis 
                      stroke="#64748b" 
                      tick={{ fontSize: 10 }} 
                      domain={['auto', 'auto']}
                      tickFormatter={(v) => `$${v.toFixed(0)}`}
                    />
                    <Tooltip 
                      contentStyle={{ backgroundColor: "#0f172a", borderColor: "#334155", borderRadius: "12px", fontSize: "11px", color: "#fff" }}
                      formatter={(val: any) => [`$${Number(val).toFixed(2)}`, "Price"]}
                    />
                    <ReferenceLine y={dHigh} stroke="#ef4444" strokeDasharray="4 4" label={{ value: "Donchian Res.", fill: "#ef4444", fontSize: 10, position: "top" }} />
                    <ReferenceLine y={dLow} stroke="#10b981" strokeDasharray="4 4" label={{ value: "Donchian Supp.", fill: "#10b981", fontSize: 10, position: "bottom" }} />
                    {analysis?.technical?.trailing_stop && (
                      <ReferenceLine y={analysis.technical.trailing_stop} stroke="#eab308" strokeDasharray="2 2" label={{ value: "Chandelier Stop", fill: "#eab308", fontSize: 10 }} />
                    )}
                    <Area 
                      type="monotone" 
                      dataKey="price" 
                      stroke="#f59e0b" 
                      strokeWidth={2.5} 
                      fillOpacity={1} 
                      fill="url(#goldGradient)" 
                    />
                  </AreaChart>
                </ResponsiveContainer>
              ) : (
                <div className="h-full flex items-center justify-center text-xs text-slate-500">
                  Loading streaming market candles...
                </div>
              )}
            </div>
          </div>

          {/* 3. The 3 AI Quantitative Agents Hub */}
          <div className="bg-slate-900 border border-slate-800 rounded-2xl p-5 shadow-xl space-y-4">
            <h3 className="text-xs font-bold text-white uppercase tracking-wider flex items-center gap-2">
              <Cpu className="h-4 w-4 text-gold-400" /> Council of the 3 Specialized Quantitative AI Agents
            </h3>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-xs">

              {/* AGENT 1: Macro & Fundamental Agent */}
              <div className="bg-slate-800/40 p-4 rounded-xl border border-slate-700/60 flex flex-col justify-between space-y-3">
                <div>
                  <div className="flex justify-between items-center mb-2">
                    <span className="font-bold text-gold-400 flex items-center gap-1.5">
                      <span>🤖</span> Agent 1: Macro Intelligence
                    </span>
                    <span className="text-[9px] px-2 py-0.5 rounded-full font-mono bg-purple-500/20 text-purple-300 border border-purple-500/30">
                      {analysis?.macro?.ai_provider || "Groq LPU"}
                    </span>
                  </div>
                  <p className="text-slate-300 italic text-[11px] leading-relaxed">
                    "{analysis?.macro?.ai_insight || analysis?.macro?.summary || "Macro sentiment balanced; tracking DXY fluctuations and real interest rate yields."}"
                  </p>
                </div>
                <div className="space-y-1.5 pt-2 border-t border-slate-700/50 text-[11px]">
                  <div className="flex justify-between">
                    <span className="text-slate-400">Sentiment Score:</span>
                    <span className="font-mono font-bold text-white">{analysis?.macro?.sentiment_score ?? 0} / 10</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-slate-400">Risk Drivers:</span>
                    <span className="text-slate-200 truncate max-w-[140px]">{analysis?.macro?.macro_risks || "FOMC / CPI"}</span>
                  </div>
                </div>
              </div>

              {/* AGENT 2: Technical & Microstructure Agent */}
              <div className="bg-slate-800/40 p-4 rounded-xl border border-slate-700/60 flex flex-col justify-between space-y-3">
                <div>
                  <div className="flex justify-between items-center mb-2">
                    <span className="font-bold text-emerald-400 flex items-center gap-1.5">
                      <span>📊</span> Agent 2: Technical Structure
                    </span>
                    <span className="text-[9px] px-2 py-0.5 rounded-full font-mono bg-emerald-500/20 text-emerald-300 border border-emerald-500/30">
                      Donchian 20 + EMA
                    </span>
                  </div>
                  <div className="grid grid-cols-2 gap-2 text-[11px] mt-1">
                    <div className="bg-slate-900/60 p-2 rounded-lg border border-slate-800">
                      <span className="text-slate-400 text-[10px] block">RSI (14)</span>
                      <b className={`font-mono text-sm ${
                        (analysis?.technical?.rsi ?? 50) > 70 ? "text-red-400" : (analysis?.technical?.rsi ?? 50) < 30 ? "text-emerald-400" : "text-white"
                      }`}>
                        {analysis?.technical?.rsi ?? 50.0}
                      </b>
                    </div>
                    <div className="bg-slate-900/60 p-2 rounded-lg border border-slate-800">
                      <span className="text-slate-400 text-[10px] block">ATR (14) Volatility</span>
                      <b className="font-mono text-sm text-gold-400">${analysis?.technical?.atr_value ?? 8.7}</b>
                    </div>
                  </div>
                </div>
                <div className="space-y-1.5 pt-2 border-t border-slate-700/50 text-[11px]">
                  <div className="flex justify-between">
                    <span className="text-slate-400">1H Trend (EMA 50/200):</span>
                    <span className="font-bold capitalize text-white">{analysis?.technical?.trend_h4 ?? "sideways"}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-slate-400">Signal Strength:</span>
                    <span className="font-mono font-bold text-emerald-400">{analysis?.technical?.signal_strength ?? 50}/100</span>
                  </div>
                </div>
              </div>

              {/* AGENT 3: Risk & Position Sizing Agent */}
              <div className="bg-slate-800/40 p-4 rounded-xl border border-slate-700/60 flex flex-col justify-between space-y-3">
                <div>
                  <div className="flex justify-between items-center mb-2">
                    <span className="font-bold text-cyan-400 flex items-center gap-1.5">
                      <span>🛡️</span> Agent 3: Risk Governance
                    </span>
                    <span className={`text-[9px] px-2 py-0.5 rounded-full font-mono font-bold border ${
                      analysis?.risk?.approved 
                        ? "bg-emerald-500/20 text-emerald-300 border-emerald-500/30" 
                        : "bg-amber-500/20 text-amber-300 border-amber-500/30"
                    }`}>
                      {analysis?.risk?.approved ? "Approved" : "Standby / Veto"}
                    </span>
                  </div>
                  <p className="text-slate-300 text-[11px] leading-relaxed">
                    {analysis?.risk?.rejection_reason || "Deterministic limits verified: 0.50% max account capital risk per trade."}
                  </p>
                </div>
                <div className="space-y-1.5 pt-2 border-t border-slate-700/50 text-[11px] font-mono">
                  <div className="flex justify-between">
                    <span className="text-slate-400 font-sans">Calculated Position:</span>
                    <span className="font-bold text-gold-400">{analysis?.risk?.calculated_lots ?? 0.0} lots</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-slate-400 font-sans">Risk-to-Reward:</span>
                    <span className="font-bold text-emerald-400">1:{analysis?.risk?.rr_ratio ?? "2.0"}</span>
                  </div>
                </div>
              </div>

            </div>
          </div>

          {/* 4. Recent Signals Table (with Clear Signals Option) */}
          <div className="bg-slate-900 border border-slate-800 rounded-2xl p-5 shadow-xl space-y-4">
            <div className="flex items-center justify-between">
              <div>
                <h3 className="text-xs font-bold text-white uppercase tracking-wider flex items-center gap-2">
                  <BarChart2 className="h-4 w-4 text-gold-400" /> Recent Trading Signals Journal
                </h3>
                <p className="text-[11px] text-slate-400 mt-0.5">
                  Historical and active breakout execution triggers logged by the strategy engine
                </p>
              </div>

              {/* Clear Stale Signals Button */}
              {signals.length > 0 && (
                <button
                  onClick={clearSignals}
                  disabled={clearingSignals}
                  className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-red-500/20 text-slate-300 hover:text-red-400 border border-slate-700 transition text-[11px] flex items-center gap-1.5 font-semibold"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                  {clearingSignals ? "Clearing..." : "Purge Signals History"}
                </button>
              )}
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-800/80 text-slate-400 uppercase text-[10px] font-mono">
                  <tr>
                    <th className="p-3">Timestamp</th>
                    <th className="p-3">Symbol</th>
                    <th className="p-3">Direction</th>
                    <th className="p-3">Entry Price</th>
                    <th className="p-3">Stop Loss</th>
                    <th className="p-3">Take Profit</th>
                    <th className="p-3">R:R</th>
                    <th className="p-3">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800">
                  {signals.length > 0 ? signals.map((sig) => {
                    const isSigBuy = sig.direction === 'BUY' || sig.direction === 'LONG';
                    const sigDate = new Date(sig.timestamp);
                    const formattedDate = `${sigDate.toLocaleDateString([], { day: '2-digit', month: 'short' })} ${sigDate.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}`;
                    return (
                      <tr key={sig.id} className="hover:bg-slate-800/40">
                        <td className="p-3 font-mono text-slate-400">{formattedDate}</td>
                        <td className="p-3 font-bold text-white">{sig.symbol}</td>
                        <td className={`p-3 font-bold font-mono ${isSigBuy ? 'text-emerald-400' : 'text-red-400'}`}>
                          {sig.direction}
                        </td>
                        <td className="p-3 font-mono">${sig.entry_price ?? "—"}</td>
                        <td className="p-3 font-mono text-red-400">${sig.stop_loss ?? "—"}</td>
                        <td className="p-3 font-mono text-emerald-400">${sig.take_profit ?? "—"}</td>
                        <td className="p-3 font-mono text-gold-400">1:{sig.risk_reward ?? "2.0"}</td>
                        <td className="p-3">
                          <span className={`px-2 py-0.5 rounded-full font-mono text-[10px] ${
                            sig.status === 'active' 
                              ? 'bg-emerald-500/15 text-emerald-400 border border-emerald-500/30' 
                              : 'bg-slate-800 text-slate-400'
                          }`}>
                            {sig.status === 'active' ? 'Active' : 'Archived / Expired'}
                          </span>
                        </td>
                      </tr>
                    );
                  }) : (
                    <tr>
                      <td colSpan={8} className="text-center py-8 text-slate-500 space-y-1">
                        <CheckCircle2 className="h-6 w-6 text-slate-600 mx-auto mb-1.5" />
                        <p className="font-medium text-slate-400">No active or legacy signals in registry.</p>
                        <p className="text-[11px] text-slate-500">All stale test orders purged. The system will record a fresh entry upon confirmed 1H Donchian breakout.</p>
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>

          {/* 5. Live News & Real-Time Sentiment */}
          {news && news.length > 0 && (
            <div className="bg-slate-900 border border-slate-800 rounded-2xl p-5 shadow-xl space-y-3.5">
              <h3 className="text-xs font-bold text-white uppercase tracking-wider flex items-center gap-2">
                <Newspaper className="h-4 w-4 text-gold-400" /> Market Intelligence &amp; AI Sentiment Feed
              </h3>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                {news.slice(0, 4).map((item: any) => (
                  <div key={item.id} className="p-3 bg-slate-800/40 rounded-xl border border-slate-700/40 flex flex-col justify-between">
                    <div>
                      <a href={item.url} target="_blank" rel="noopener noreferrer" className="text-xs font-semibold text-white hover:text-gold-400 transition line-clamp-2">
                        {item.title}
                      </a>
                      <p className="text-[11px] text-slate-400 mt-1 line-clamp-2">{item.explanation}</p>
                    </div>
                    <div className="flex items-center justify-between mt-2.5 pt-2 border-t border-slate-700/40 text-[10px] font-mono">
                      <span className="text-slate-400">{item.source}</span>
                      <span className={`px-1.5 py-0.2 rounded ${item.impact === 'high' ? 'bg-red-500/20 text-red-400' : 'bg-gold-500/20 text-gold-400'}`}>
                        {item.impact}
                      </span>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

        </div>

      </main>
    </div>
  );
}
