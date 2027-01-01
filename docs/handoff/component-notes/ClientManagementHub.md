You are given a task to integrate an existing React component in the codebase

The codebase should support:
- shadcn project structure  
- Tailwind CSS
- Typescript

If it doesn't, provide instructions on how to setup project via shadcn CLI, install Tailwind or Typescript.

Determine the default path for components and styles. 
If default path for components is not /components/ui, provide instructions on why it's important to create this folder
Copy-paste this component to /components/ui folder:
```tsx
client-management-hub.tsx
"use client";

import React, { useState, useId } from "react";
import {
  Search,
  SlidersHorizontal,
  Plus,
  ChevronRight,
  Infinity as LoopIcon,
  ExternalLink,
  MessageSquare,
  Bookmark,
  Sparkles,
  Heart,
  Smile,
  X,
} from "lucide-react";

// Platform Icon Components
export const UpworkBadge: React.FC<{ className?: string }> = ({ className = "w-5 h-5" }) => (
  <svg
    viewBox="0 0 24 24"
    fill="none"
    className={className}
    aria-label="Upwork"
  >
    <circle cx="12" cy="12" r="11" fill="#14A800" />
    <path
      d="M16.8 8.2c-.9 0-1.7.5-2.1 1.2-.6-1-1.3-2.1-1.8-2.9l-.6 1.4c.5.8 1.1 1.7 1.7 2.6-.1.6-.2 1.3-.2 1.9 0 1.5.8 2.6 2.1 2.6 1.3 0 2.2-1.1 2.2-2.7 0-1.7-.9-2.7-2.3-2.7zm.1 4c-.5 0-.8-.5-.8-1.3 0-.4.1-.9.1-1.3.3-.4.6-.6.9-.6.6 0 .9.5.9 1.4 0 .9-.3 1.8-1 1.8zM7.2 6.5v5.8c0 1.2.7 2 1.7 2s1.7-.8 1.7-2V6.5h1.5v5.8c0 1.9-1.3 3.3-3.2 3.3-1.9 0-3.2-1.4-3.2-3.3V6.5h1.5z"
      fill="#FFFFFF"
    />
  </svg>
);

export const FreelancerBadge: React.FC<{ className?: string }> = ({ className = "w-5 h-5" }) => (
  <svg
    viewBox="0 0 24 24"
    fill="none"
    className={className}
    aria-label="Freelancer"
  >
    <circle cx="12" cy="12" r="11" fill="#29B2FE" />
    <path
      d="M17.8 7.2L6.2 10.9l4.6 2.2-1.3 3.8 2.4-2.4 3.7 2.4 2.2-9.7z"
      fill="#FFFFFF"
    />
  </svg>
);

export const FiverrBadge: React.FC<{ className?: string }> = ({ className = "w-5 h-5" }) => (
  <svg
    viewBox="0 0 24 24"
    fill="none"
    className={className}
    aria-label="Fiverr"
  >
    <circle cx="12" cy="12" r="11" fill="#1DBF73" />
    <path
      d="M10.8 7.2v1.5h-1.4c-.6 0-.9.3-.9.9v1.2h2.3v1.6H8.5v5.1H6.7v-5.1H5.5v-1.6h1.2V9.6c0-1.7 1.1-2.4 2.7-2.4h1.4zm5.5 2.8h-1.8v1.6h1.8v5.8h1.8v-7.4zm-1.8-2.3a1.1 1.1 0 102.2 0 1.1 1.1 0 00-2.2 0z"
      fill="#FFFFFF"
    />
  </svg>
);

// Hand Cursor Icon matching design reference
const HandPointerIcon: React.FC<{ className?: string }> = ({ className = "w-5 h-5" }) => (
  <svg
    viewBox="0 0 24 24"
    fill="none"
    className={className}
    xmlns="http://www.w3.org/2000/svg"
  >
    <path
      d="M9 11V4.5a1.5 1.5 0 0 1 3 0V11m0-3.5a1.5 1.5 0 0 1 3 0V11m0-2a1.5 1.5 0 0 1 3 0v4.5a6.5 6.5 0 0 1-6.5 6.5h-1A6.5 6.5 0 0 1 4 13.5v-1.8a1.5 1.5 0 0 1 2.56-1.06L9 13"
      stroke="#1E293B"
      strokeWidth="1.5"
      strokeLinecap="round"
      strokeLinejoin="round"
      fill="#FFFFFF"
    />
  </svg>
);

export type PlatformType = "upwork" | "freelancer" | "fiverr";

export interface ClientItem {
  id: string;
  name: string;
  role: string;
  company: string;
  avatar: string;
  platform: PlatformType;
  sector: string;
  budget: string | number;
  ringProgress?: number; // 0 to 100
  ringGradientStart?: string;
  ringGradientEnd?: string;
  starred?: boolean;
}

export interface AgreementsOverviewData {
  signedContracts: number;
  ongoingNegotiations: number;
  onViewDetails?: () => void;
}

export interface ClientsSourceData {
  upwork: number;
  freelancer: number;
  fiverr: number;
  insightText?: string;
  onViewDetails?: () => void;
}

export interface CopilotQuickAction {
  id: string;
  label: string;
  icon: "heart" | "smile" | "sparkles";
  prompt?: string;
}

export interface ClientManagementHubProps {
  brandName?: string;
  clients?: ClientItem[];
  activeTab?: string;
  tabs?: string[];
  onTabChange?: (tab: string) => void;
  agreements?: AgreementsOverviewData;
  clientSources?: ClientsSourceData;
  quickActions?: CopilotQuickAction[];
  referralUrl?: string;
  onAddClient?: () => void;
  onSelectClient?: (client: ClientItem) => void;
  className?: string;
}

// Avatar Circular Progress Ring Component
const AvatarProgressRing: React.FC<{
  src: string;
  alt: string;
  progress?: number;
  gradientStart?: string;
  gradientEnd?: string;
  size?: number;
  ringWidth?: number;
}> = ({
  src,
  alt,
  progress = 75,
  gradientStart = "#818CF8",
  gradientEnd = "#EC4899",
  size = 56,
  ringWidth = 2.5,
}) => {
  const radius = (size - ringWidth * 2) / 2;
  const circumference = 2 * Math.PI * radius;
  const strokeDashoffset = circumference - (progress / 100) * circumference;
  const gradientId = useId().replace(/:/g, "_");

  return (
    <div
      className="relative flex items-center justify-center select-none"
      style={{ width: size, height: size }}
    >
      <svg
        className="absolute inset-0 -rotate-90 pointer-events-none"
        width={size}
        height={size}
      >
        <defs>
          <linearGradient id={`grad-${gradientId}`} x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stopColor={gradientStart} />
            <stop offset="100%" stopColor={gradientEnd} />
          </linearGradient>
        </defs>
        {/* Track */}
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          fill="none"
          stroke="currentColor"
          strokeWidth={ringWidth}
          className="text-slate-100 dark:text-slate-800"
        />
        {/* Dynamic Progress Stroke */}
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          fill="none"
          stroke={`url(#grad-${gradientId})`}
          strokeWidth={ringWidth}
          strokeDasharray={circumference}
          strokeDashoffset={strokeDashoffset}
          strokeLinecap="round"
          className="transition-all duration-700 ease-out"
        />
      </svg>
      {/* Avatar Image */}
      <img
        src={src}
        alt={alt}
        className="rounded-full object-cover shadow-inner"
        style={{
          width: size - ringWidth * 5,
          height: size - ringWidth * 5,
        }}
        loading="lazy"
      />
    </div>
  );
};

export function ClientManagementHub({
  brandName = "LoopAI",
  clients: initialClients = defaultClients,
  activeTab: controlledTab,
  tabs = ["Overview", "Clients", "Projects", "Inbox", "Analytics"],
  onTabChange,
  agreements = defaultAgreements,
  clientSources = defaultSources,
  quickActions = defaultQuickActions,
  referralUrl = "#",
  onAddClient,
  onSelectClient,
  className = "",
}: ClientManagementHubProps) {
  const [currentTab, setCurrentTab] = useState(controlledTab || "Clients");
  const [activeFilter, setActiveFilter] = useState<"all" | PlatformType>("all");
  const [searchQuery, setSearchQuery] = useState("");
  const [showSearchInput, setShowSearchInput] = useState(false);
  const [clients, setClients] = useState<ClientItem[]>(initialClients);
  const [activeCardId, setActiveCardId] = useState<string>("james-wilson");
  const [copilotInput, setCopilotInput] = useState("");
  const [copilotResponse, setCopilotResponse] = useState<string | null>(null);
  const [isCopilotTyping, setIsCopilotTyping] = useState(false);
  const [showAddModal, setShowAddModal] = useState(false);

  // New Client Form State
  const [newClientName, setNewClientName] = useState("");
  const [newClientRole, setNewClientRole] = useState("");
  const [newClientCompany, setNewClientCompany] = useState("");
  const [newClientPlatform, setNewClientPlatform] = useState<PlatformType>("upwork");
  const [newClientSector, setNewClientSector] = useState("UX/UI Design");
  const [newClientBudget, setNewClientBudget] = useState("150");

  const handleTabClick = (tab: string) => {
    setCurrentTab(tab);
    onTabChange?.(tab);
  };

  const handleFilterClick = (filter: "all" | PlatformType) => {
    setActiveFilter(filter);
  };

  const toggleStar = (id: string, e: React.MouseEvent) => {
    e.stopPropagation();
    setClients((prev) =>
      prev.map((c) => (c.id === id ? { ...c, starred: !c.starred } : c))
    );
  };

  // Filter clients
  const filteredClients = clients.filter((client) => {
    const matchesFilter =
      activeFilter === "all" ? true : client.platform === activeFilter;
    const matchesSearch =
      client.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
      client.role.toLowerCase().includes(searchQuery.toLowerCase()) ||
      client.company.toLowerCase().includes(searchQuery.toLowerCase()) ||
      client.sector.toLowerCase().includes(searchQuery.toLowerCase());
    return matchesFilter && matchesSearch;
  });

  const getPlatformCount = (platform: PlatformType) => {
    return clients.filter((c) => c.platform === platform).length;
  };

  const handleCopilotSubmit = (text?: string) => {
    const prompt = text || copilotInput;
    if (!prompt.trim()) return;

    setIsCopilotTyping(true);
    setCopilotResponse(null);

    setTimeout(() => {
      setIsCopilotTyping(false);
      if (prompt.toLowerCase().includes("relationship")) {
        setCopilotResponse(
          "Schedule a quarterly roadmap sync with James Wilson and send milestone updates to FinServe to strengthen retention."
        );
      } else if (prompt.toLowerCase().includes("client") || prompt.toLowerCase().includes("find")) {
        setCopilotResponse(
          "Target active requests in SaaS design on Upwork and pitch your recent BrandLift case study to win higher-budget leads."
        );
      } else {
        setCopilotResponse(
          "Analyzed your hub: your top budget accounts are in Media ($250/hr). Focus follow-ups on ongoing negotiations to close 5 open deals."
        );
      }
    }, 500);

    setCopilotInput("");
  };

  const handleCreateClient = (e: React.FormEvent) => {
    e.preventDefault();
    if (!newClientName.trim()) return;

    const newClient: ClientItem = {
      id: `client-${Date.now()}`,
      name: newClientName.trim(),
      role: newClientRole.trim() || "Head of Product",
      company: newClientCompany.trim() || "Alpha Corp",
      avatar: "https://cdn.21st.dev/assets/mirror/90/90d94a5b63fd27185d1120eb3d7fb93ebc9bccf10dc83604ec6c40dd5307a366.jpg",
      platform: newClientPlatform,
      sector: newClientSector,
      budget: `$${newClientBudget}`,
      ringProgress: 75,
      ringGradientStart: "#6366F1",
      ringGradientEnd: "#EC4899",
      starred: false,
    };

    setClients((prev) => [newClient, ...prev]);
    setActiveCardId(newClient.id);
    setShowAddModal(false);
    setNewClientName("");
    setNewClientRole("");
    setNewClientCompany("");
  };

  const renderPlatformBadge = (platform: PlatformType, size = "w-4 h-4") => {
    switch (platform) {
      case "upwork":
        return <UpworkBadge className={size} />;
      case "freelancer":
        return <FreelancerBadge className={size} />;
      case "fiverr":
        return <FiverrBadge className={size} />;
    }
  };

  // Dual progress calculation for Agreements
  const totalAgreements = agreements.signedContracts + agreements.ongoingNegotiations;
  const signedPercentage = totalAgreements > 0 ? (agreements.signedContracts / totalAgreements) * 100 : 64.3;

  // Multi-color distribution for Clients Source
  const totalSources = clientSources.upwork + clientSources.freelancer + clientSources.fiverr;
  const upworkPct = totalSources > 0 ? (clientSources.upwork / totalSources) * 100 : 50;
  const freelancerPct = totalSources > 0 ? (clientSources.freelancer / totalSources) * 100 : 35.7;
  const fiverrPct = totalSources > 0 ? (clientSources.fiverr / totalSources) * 100 : 14.3;

  return (
    <div
      className={`relative w-full max-w-7xl mx-auto rounded-3xl bg-white/95 dark:bg-[#111222]/95 border border-[#E5E1F9] dark:border-slate-800/80 shadow-[0_24px_64px_rgba(79,70,229,0.07)] dark:shadow-[0_24px_64px_rgba(0,0,0,0.5)] p-4 sm:p-6 lg:p-7 backdrop-blur-xl transition-all ${className}`}
    >
      {/* Top Header Navigation */}
      <header className="flex flex-col md:flex-row items-center justify-between gap-4 pb-6 border-b border-slate-100 dark:border-slate-800/60">
        {/* Brand Pill & Platform Integrations */}
        <div className="flex items-center gap-3 w-full md:w-auto justify-between md:justify-start">
          <div className="flex items-center gap-2 px-3 py-1.5 rounded-full bg-slate-50 dark:bg-slate-800/80 border border-slate-200/60 dark:border-slate-700/60 shadow-sm">
            <div className="w-7 h-7 rounded-full bg-gradient-to-tr from-indigo-600 to-violet-600 flex items-center justify-center text-white shadow-sm shadow-indigo-500/25">
              <LoopIcon className="w-4 h-4 stroke-[2.5]" />
            </div>
            <span className="font-bold text-sm tracking-tight text-slate-800 dark:text-white">
              {brandName}
            </span>
          </div>

          {/* Integration Badges Group */}
          <div className="flex items-center -space-x-1 pl-1">
            <div className="rounded-full ring-2 ring-white dark:ring-slate-900 shadow-sm hover:scale-110 transition-transform cursor-pointer" title="Upwork Connected">
              <UpworkBadge className="w-6 h-6" />
            </div>
            <div className="rounded-full ring-2 ring-white dark:ring-slate-900 shadow-sm hover:scale-110 transition-transform cursor-pointer" title="Freelancer Connected">
              <FreelancerBadge className="w-6 h-6" />
            </div>
            <div className="rounded-full ring-2 ring-white dark:ring-slate-900 shadow-sm hover:scale-110 transition-transform cursor-pointer" title="Fiverr Connected">
              <FiverrBadge className="w-6 h-6" />
            </div>
            <button
              type="button"
              onClick={onAddClient}
              className="w-6 h-6 rounded-full bg-slate-100 hover:bg-slate-200 dark:bg-slate-800 dark:hover:bg-slate-700 text-slate-600 dark:text-slate-300 ring-2 ring-white dark:ring-slate-900 flex items-center justify-center text-xs font-semibold transition-all"
              title="Add Platform Integration"
              aria-label="Add Platform Integration"
            >
              +
            </button>
          </div>
        </div>

        {/* Central Pill Navigation Tabs */}
        <nav className="flex items-center p-1 rounded-full bg-slate-100/90 dark:bg-slate-800/60 border border-slate-200/50 dark:border-slate-700/40 text-xs sm:text-sm font-medium">
          {tabs.map((tab) => {
            const isActive = currentTab === tab;
            return (
              <button
                key={tab}
                type="button"
                onClick={() => handleTabClick(tab)}
                className={`relative px-4 py-1.5 rounded-full transition-all duration-200 ${
                  isActive
                    ? "bg-white dark:bg-slate-900 text-slate-900 dark:text-white font-semibold shadow-sm shadow-slate-200 dark:shadow-none"
                    : "text-slate-500 hover:text-slate-900 dark:text-slate-400 dark:hover:text-white"
                }`}
              >
                {tab}
              </button>
            );
          })}
        </nav>

        {/* Right Search, Filter & Action Button */}
        <div className="flex items-center gap-2 w-full md:w-auto justify-end">
          {showSearchInput ? (
            <div className="relative flex items-center">
              <input
                type="text"
                placeholder="Search clients..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                autoFocus
                className="w-44 sm:w-56 pl-8 pr-7 py-1.5 text-xs rounded-full bg-slate-50 dark:bg-slate-800/80 border border-slate-200 dark:border-slate-700 focus:outline-none focus:ring-2 focus:ring-indigo-500 text-slate-800 dark:text-slate-100"
              />
              <Search className="w-3.5 h-3.5 text-slate-400 absolute left-2.5" />
              <button
                type="button"
                onClick={() => {
                  setShowSearchInput(false);
                  setSearchQuery("");
                }}
                className="absolute right-2 text-slate-400 hover:text-slate-600 dark:hover:text-slate-200"
                aria-label="Close search"
              >
                <X className="w-3.5 h-3.5" />
              </button>
            </div>
          ) : (
            <button
              type="button"
              onClick={() => setShowSearchInput(true)}
              className="p-2 rounded-full hover:bg-slate-100 dark:hover:bg-slate-800 text-slate-500 dark:text-slate-400 transition-colors"
              title="Search Clients"
              aria-label="Search Clients"
            >
              <Search className="w-4 h-4" />
            </button>
          )}

          <button
            type="button"
            onClick={() => setActiveFilter("all")}
            className="p-2 rounded-full hover:bg-slate-100 dark:hover:bg-slate-800 text-slate-500 dark:text-slate-400 transition-colors"
            title="Filter Settings"
            aria-label="Filter Settings"
          >
            <SlidersHorizontal className="w-4 h-4" />
          </button>

          <button
            type="button"
            onClick={() => setShowAddModal(true)}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-full bg-[#5B6BF0] hover:bg-[#4C5CE6] text-white text-xs sm:text-sm font-medium shadow-md shadow-indigo-500/25 active:scale-95 transition-all"
          >
            <Plus className="w-3.5 h-3.5 stroke-[2.5]" />
            <span>Add new Client</span>
          </button>
        </div>
      </header>

      {/* Main Body Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 mt-6 items-start">
        {/* Left Side: Client Management & Grid */}
        <div className="lg:col-span-8 flex flex-col gap-5">
          {/* Section Header & Filter Pills */}
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <h2 className="text-lg font-bold tracking-tight text-slate-900 dark:text-white">
              Manage Clients
            </h2>

            {/* Filter Pills with Counts */}
            <div className="flex items-center gap-2 overflow-x-auto pb-1 sm:pb-0 scrollbar-none text-xs">
              <button
                type="button"
                onClick={() => handleFilterClick("all")}
                className={`px-3.5 py-1.5 rounded-full transition-all whitespace-nowrap font-medium ${
                  activeFilter === "all"
                    ? "bg-slate-100 dark:bg-slate-800 text-slate-900 dark:text-white border border-slate-300 dark:border-slate-700 shadow-sm"
                    : "text-slate-500 hover:text-slate-800 dark:text-slate-400 dark:hover:text-slate-200"
                }`}
              >
                All Clients
              </button>
              <button
                type="button"
                onClick={() => handleFilterClick("freelancer")}
                className={`px-3 py-1.5 rounded-full transition-all whitespace-nowrap font-medium ${
                  activeFilter === "freelancer"
                    ? "bg-sky-50 dark:bg-sky-950/40 text-sky-700 dark:text-sky-300 border border-sky-300/80 dark:border-sky-700/80 shadow-sm"
                    : "text-slate-500 hover:text-slate-800 dark:text-slate-400 dark:hover:text-slate-200"
                }`}
              >
                Freelancer ({getPlatformCount("freelancer")})
              </button>
              <button
                type="button"
                onClick={() => handleFilterClick("fiverr")}
                className={`px-3 py-1.5 rounded-full transition-all whitespace-nowrap font-medium ${
                  activeFilter === "fiverr"
                    ? "bg-emerald-50 dark:bg-emerald-950/40 text-emerald-700 dark:text-emerald-300 border border-emerald-300/80 dark:border-emerald-700/80 shadow-sm"
                    : "text-slate-500 hover:text-slate-800 dark:text-slate-400 dark:hover:text-slate-200"
                }`}
              >
                Fiverr ({getPlatformCount("fiverr")})
              </button>
              <button
                type="button"
                onClick={() => handleFilterClick("upwork")}
                className={`px-3 py-1.5 rounded-full transition-all whitespace-nowrap font-medium ${
                  activeFilter === "upwork"
                    ? "bg-green-50 dark:bg-green-950/40 text-green-700 dark:text-green-300 border border-green-300/80 dark:border-green-700/80 shadow-sm"
                    : "text-slate-500 hover:text-slate-800 dark:text-slate-400 dark:hover:text-slate-200"
                }`}
              >
                Upwork ({getPlatformCount("upwork")})
              </button>
            </div>
          </div>

          {/* 3x4 Client Cards Grid */}
          <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 xl:grid-cols-4 gap-3.5">
            {filteredClients.map((client) => {
              const isSelected = activeCardId === client.id;

              return (
                <div
                  key={client.id}
                  onClick={() => {
                    setActiveCardId(client.id);
                    onSelectClient?.(client);
                  }}
                  className={`group relative rounded-2xl bg-white dark:bg-slate-900 border transition-all duration-200 cursor-pointer p-3.5 flex flex-col justify-between ${
                    isSelected
                      ? "border-indigo-400 dark:border-indigo-500 shadow-xl shadow-indigo-500/10 dark:shadow-indigo-950/40 -translate-y-0.5 ring-2 ring-indigo-400/20"
                      : "border-slate-200/80 dark:border-slate-800/80 hover:border-slate-300 dark:hover:border-slate-700 shadow-sm hover:shadow-md"
                  }`}
                >
                  {/* Top Action Bar on Selected Card */}
                  {isSelected && (
                    <div className="flex items-center justify-between pb-1 animate-fadeIn">
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          handleCopilotSubmit(`Draft intro message to ${client.name} (${client.company})`);
                        }}
                        className="w-6 h-6 rounded-full bg-slate-100 hover:bg-slate-200 dark:bg-slate-800 dark:hover:bg-slate-700 flex items-center justify-center text-slate-600 dark:text-slate-300 transition-colors"
                        title="Message Client"
                        aria-label="Message Client"
                      >
                        <MessageSquare className="w-3 h-3" />
                      </button>
                      <button
                        type="button"
                        onClick={(e) => toggleStar(client.id, e)}
                        className={`w-6 h-6 rounded-full flex items-center justify-center transition-colors ${
                          client.starred
                            ? "bg-amber-100 text-amber-600 dark:bg-amber-950 dark:text-amber-400"
                            : "bg-slate-100 hover:bg-slate-200 dark:bg-slate-800 dark:hover:bg-slate-700 text-slate-400"
                        }`}
                        title="Bookmark Client"
                        aria-label="Bookmark Client"
                      >
                        <Bookmark className="w-3 h-3" />
                      </button>
                    </div>
                  )}

                  {/* Avatar with Circular Arc Ring */}
                  <div className="flex flex-col items-center pt-1">
                    <AvatarProgressRing
                      src={client.avatar}
                      alt={client.name}
                      progress={client.ringProgress || 70}
                      gradientStart={client.ringGradientStart || "#818CF8"}
                      gradientEnd={client.ringGradientEnd || "#EC4899"}
                      size={isSelected ? 62 : 54}
                    />

                    {/* Name & Role */}
                    <h3 className="mt-2 font-semibold text-xs sm:text-sm text-slate-800 dark:text-slate-100 text-center leading-tight">
                      {client.name}
                    </h3>
                    <p className="text-[11px] text-slate-400 dark:text-slate-500 text-center mt-0.5 leading-tight truncate max-w-full">
                      {client.role}, {client.company}
                    </p>
                  </div>

                  {/* Hand Pointer on Active Card */}
                  {isSelected && (
                    <div className="absolute right-3 top-1/2 -translate-y-2 pointer-events-none drop-shadow-md z-10 transition-transform">
                      <HandPointerIcon className="w-5 h-5" />
                    </div>
                  )}

                  {/* 3-Column Metadata Row */}
                  <div className="mt-3.5 pt-2.5 border-t border-slate-100 dark:border-slate-800/80 grid grid-cols-3 gap-1 text-center items-center">
                    {/* From */}
                    <div className="flex flex-col items-center">
                      <span className="text-[10px] text-slate-400 dark:text-slate-500 font-medium">
                        From
                      </span>
                      <div className="mt-1 flex items-center justify-center">
                        {renderPlatformBadge(client.platform, "w-4 h-4")}
                      </div>
                    </div>

                    {/* Sector */}
                    <div className="flex flex-col items-center">
                      <span className="text-[10px] text-slate-400 dark:text-slate-500 font-medium">
                        Sector
                      </span>
                      <span className="mt-1 text-[11px] font-semibold text-slate-700 dark:text-slate-300 truncate max-w-[80px]">
                        {client.sector}
                      </span>
                    </div>

                    {/* Budget */}
                    <div className="flex flex-col items-center">
                      <span className="text-[10px] text-slate-400 dark:text-slate-500 font-medium">
                        Budget
                      </span>
                      <span className="mt-1 text-xs font-bold text-slate-900 dark:text-white">
                        {typeof client.budget === "number" ? `$${client.budget}` : client.budget}
                      </span>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>

          {filteredClients.length === 0 && (
            <div className="p-8 text-center rounded-2xl bg-slate-50 dark:bg-slate-800/50 border border-dashed border-slate-200 dark:border-slate-700">
              <p className="text-sm text-slate-500 dark:text-slate-400">
                No clients match your filter criteria.
              </p>
              <button
                type="button"
                onClick={() => {
                  setActiveFilter("all");
                  setSearchQuery("");
                }}
                className="mt-2 text-xs font-semibold text-indigo-600 dark:text-indigo-400 hover:underline"
              >
                Reset filters
              </button>
            </div>
          )}
        </div>

        {/* Right Sidebar Widgets */}
        <aside className="lg:col-span-4 flex flex-col gap-4">
          {/* Widget 1: Agreements Overview */}
          <div className="rounded-2xl bg-white dark:bg-slate-900 border border-slate-200/80 dark:border-slate-800/80 p-4 shadow-sm hover:shadow-md transition-shadow">
            <div className="flex items-center justify-between pb-3">
              <h3 className="font-semibold text-sm text-slate-800 dark:text-slate-100">
                Agreements Overview
              </h3>
              <button
                type="button"
                onClick={agreements.onViewDetails}
                className="text-slate-400 hover:text-slate-600 dark:hover:text-slate-200 p-1"
                aria-label="View Agreements Details"
              >
                <ChevronRight className="w-4 h-4" />
              </button>
            </div>

            {/* Custom Dual Progress Bar */}
            <div className="relative mt-1">
              <div className="w-full h-8 rounded-xl overflow-hidden flex border border-slate-200/50 dark:border-slate-700/50">
                {/* Signed Contracts Segment */}
                <div
                  style={{ width: `${signedPercentage}%` }}
                  className="h-full bg-gradient-to-r from-[#FEF9C3] via-[#DCFCE7] to-[#A7F3D0] dark:from-[#365314]/80 dark:via-[#14532D]/80 dark:to-[#065F46]/80 transition-all duration-500"
                  title={`Signed Contracts: ${agreements.signedContracts}`}
                />

                {/* Ongoing Negotiations Segment (Striped Hatched Pattern) */}
                <div
                  style={{ width: `${100 - signedPercentage}%` }}
                  className="h-full striped-pattern bg-slate-100 dark:bg-slate-800 transition-all duration-500"
                  title={`Ongoing Negotiations: ${agreements.ongoingNegotiations}`}
                />
              </div>

              {/* Marker Pointer at Junction */}
              <div
                style={{ left: `${signedPercentage}%` }}
                className="absolute -top-1.5 -translate-x-1/2 flex flex-col items-center pointer-events-none"
              >
                <div className="w-0 h-0 border-l-[4px] border-l-transparent border-r-[4px] border-r-transparent border-t-[5px] border-t-emerald-600 dark:border-t-emerald-400" />
              </div>
            </div>

            {/* Numbers & Labels */}
            <div className="flex items-start justify-between mt-3">
              <div>
                <span className="text-xl font-bold text-slate-900 dark:text-white leading-none">
                  {agreements.signedContracts}
                </span>
                <p className="text-[11px] text-slate-500 dark:text-slate-400 mt-1">
                  Signed Contracts
                </p>
              </div>
              <div className="text-right">
                <span className="text-xl font-bold text-slate-900 dark:text-white leading-none">
                  {agreements.ongoingNegotiations}
                </span>
                <p className="text-[11px] text-slate-500 dark:text-slate-400 mt-1">
                  Ongoing Negotiations
                </p>
              </div>
            </div>
          </div>

          {/* Widget 2: Clients Source */}
          <div className="rounded-2xl bg-white dark:bg-slate-900 border border-slate-200/80 dark:border-slate-800/80 p-4 shadow-sm hover:shadow-md transition-shadow">
            <div className="flex items-center justify-between pb-3">
              <h3 className="font-semibold text-sm text-slate-800 dark:text-slate-100">
                Clients Source
              </h3>
              <button
                type="button"
                onClick={clientSources.onViewDetails}
                className="text-slate-400 hover:text-slate-600 dark:hover:text-slate-200 p-1"
                aria-label="View Clients Source Details"
              >
                <ChevronRight className="w-4 h-4" />
              </button>
            </div>

            {/* Multi-Color Segmented Bar */}
            <div className="w-full flex items-center gap-1.5 h-8">
              {/* Upwork Segment (Warm Apricot / Peach) */}
              <div
                style={{ width: `${upworkPct}%` }}
                className="h-full rounded-xl bg-gradient-to-r from-[#FEE2E2] to-[#FFEDD5] dark:from-amber-950/60 dark:to-orange-950/60 border border-orange-200/60 dark:border-orange-800/40"
                title={`Upwork: ${clientSources.upwork}`}
              />

              {/* Freelancer Segment (Aqua / Mint) */}
              <div
                style={{ width: `${freelancerPct}%` }}
                className="h-full rounded-xl bg-gradient-to-r from-[#CFFAFE] to-[#CCFBF1] dark:from-teal-950/60 dark:to-cyan-950/60 border border-teal-200/60 dark:border-teal-800/40"
                title={`Freelancer: ${clientSources.freelancer}`}
              />

              {/* Fiverr Segment (Lilac / Violet) */}
              <div
                style={{ width: `${fiverrPct}%` }}
                className="h-full rounded-xl bg-[#EDE9FE] dark:bg-purple-950/60 border border-purple-200/60 dark:border-purple-800/40"
                title={`Fiverr: ${clientSources.fiverr}`}
              />
            </div>

            {/* Dotted Drop-Lines & Numerical Counts */}
            <div className="grid grid-cols-3 gap-2 mt-2 pt-2 text-left relative">
              {/* Upwork Drop Line & Label */}
              <div className="flex flex-col relative pl-1">
                <div className="w-px h-3 border-l border-dotted border-orange-400/80 mb-1" />
                <span className="text-base font-bold text-slate-900 dark:text-white leading-none">
                  {clientSources.upwork}
                </span>
                <p className="text-[11px] text-slate-500 dark:text-slate-400 mt-0.5">
                  Upwork
                </p>
              </div>

              {/* Freelancer Drop Line & Label */}
              <div className="flex flex-col relative pl-1">
                <div className="w-px h-3 border-l border-dotted border-teal-400/80 mb-1" />
                <span className="text-base font-bold text-slate-900 dark:text-white leading-none">
                  {clientSources.freelancer}
                </span>
                <p className="text-[11px] text-slate-500 dark:text-slate-400 mt-0.5">
                  Freelancer
                </p>
              </div>

              {/* Fiverr Drop Line & Label */}
              <div className="flex flex-col relative pl-1">
                <div className="w-px h-3 border-l border-dotted border-purple-400/80 mb-1" />
                <span className="text-base font-bold text-slate-900 dark:text-white leading-none">
                  {clientSources.fiverr}
                </span>
                <p className="text-[11px] text-slate-500 dark:text-slate-400 mt-0.5">
                  Fiverr
                </p>
              </div>
            </div>

            {/* Dynamic Insight Callout Box */}
            <div className="mt-3.5 p-3 rounded-xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200/70 dark:border-slate-700/60 flex items-start gap-2.5">
              <div className="w-5 h-5 rounded-md bg-indigo-50 dark:bg-indigo-950/80 text-indigo-600 dark:text-indigo-400 flex items-center justify-center shrink-0 mt-0.5">
                <LoopIcon className="w-3.5 h-3.5" />
              </div>
              <p className="text-xs text-slate-600 dark:text-slate-300 leading-snug">
                {clientSources.insightText ||
                  "Pay attention to Fiverr, where the fewest orders come from: optimize your profile to fix this."}
              </p>
            </div>
          </div>

          {/* Widget 3: AI Copilot ("How can I help you?") */}
          <div className="rounded-2xl bg-white dark:bg-slate-900 border border-slate-200/80 dark:border-slate-800/80 p-4 shadow-sm hover:shadow-md transition-shadow">
            <div className="flex items-center justify-between pb-3">
              <div className="flex items-center gap-2">
                <div className="w-6 h-6 rounded-lg bg-indigo-600 text-white flex items-center justify-center shadow-sm shadow-indigo-500/20">
                  <LoopIcon className="w-3.5 h-3.5" />
                </div>
                <h3 className="font-semibold text-sm text-slate-900 dark:text-white">
                  How can I help you?
                </h3>
              </div>
              <a
                href={referralUrl}
                target={referralUrl.startsWith("http") ? "_blank" : undefined}
                rel={referralUrl.startsWith("http") ? "noopener noreferrer" : undefined}
                className="text-slate-400 hover:text-indigo-600 dark:hover:text-indigo-400 p-1 transition-colors"
                title="Explore loop integrations on 21st.dev"
                aria-label="Explore loop integrations on 21st.dev"
              >
                <ExternalLink className="w-4 h-4" />
              </a>
            </div>

            {/* Quick Action Chips */}
            <div className="flex flex-wrap gap-2 mt-1">
              {quickActions.map((action) => (
                <button
                  key={action.id}
                  type="button"
                  onClick={() => handleCopilotSubmit(action.prompt || action.label)}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-medium bg-slate-50 hover:bg-slate-100 dark:bg-slate-800 dark:hover:bg-slate-700 border border-slate-200/70 dark:border-slate-700/60 text-slate-700 dark:text-slate-200 transition-all active:scale-95"
                >
                  {action.icon === "heart" && (
                    <span className="w-4 h-4 rounded-full bg-rose-100 text-rose-600 dark:bg-rose-950/80 dark:text-rose-400 flex items-center justify-center text-[10px]">
                      <Heart className="w-2.5 h-2.5 fill-current" />
                    </span>
                  )}
                  {action.icon === "smile" && (
                    <span className="w-4 h-4 rounded-full bg-emerald-100 text-emerald-600 dark:bg-emerald-950/80 dark:text-emerald-400 flex items-center justify-center text-[10px]">
                      <Smile className="w-2.5 h-2.5" />
                    </span>
                  )}
                  {action.icon === "sparkles" && (
                    <span className="w-4 h-4 rounded-full bg-indigo-100 text-indigo-600 dark:bg-indigo-950/80 dark:text-indigo-400 flex items-center justify-center text-[10px]">
                      <Sparkles className="w-2.5 h-2.5" />
                    </span>
                  )}
                  <span>{action.label}</span>
                </button>
              ))}
            </div>

            {/* Copilot Response Preview */}
            {(copilotResponse || isCopilotTyping) && (
              <div className="mt-3 p-3 rounded-xl bg-indigo-50/70 dark:bg-indigo-950/30 border border-indigo-100 dark:border-indigo-900/50 text-xs text-indigo-950 dark:text-indigo-200">
                {isCopilotTyping ? (
                  <div className="flex items-center gap-1.5 text-indigo-500">
                    <Sparkles className="w-3.5 h-3.5 animate-spin" />
                    <span>Analyzing client pipelines...</span>
                  </div>
                ) : (
                  <p>{copilotResponse}</p>
                )}
              </div>
            )}

            {/* Prompt Input Box */}
            <form
              onSubmit={(e) => {
                e.preventDefault();
                handleCopilotSubmit();
              }}
              className="mt-3 relative flex items-center"
            >
              <input
                type="text"
                placeholder="Ask something..."
                value={copilotInput}
                onChange={(e) => setCopilotInput(e.target.value)}
                className="w-full pl-3.5 pr-10 py-2.5 text-xs rounded-xl bg-slate-50 dark:bg-slate-800/70 border border-slate-200/80 dark:border-slate-700/80 text-slate-800 dark:text-slate-100 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-indigo-500/30"
              />
              <button
                type="submit"
                className="absolute right-2.5 p-1 rounded-md text-slate-400 hover:text-indigo-600 dark:hover:text-indigo-400 transition-colors"
                title="Send query"
                aria-label="Send query"
              >
                <Sparkles className="w-4 h-4" />
              </button>
            </form>
          </div>
        </aside>
      </div>

      {/* Add Client Modal */}
      {showAddModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/40 backdrop-blur-sm animate-fadeIn">
          <div className="w-full max-w-md rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 p-6 shadow-2xl">
            <div className="flex items-center justify-between pb-4 border-b border-slate-100 dark:border-slate-800">
              <h3 className="text-base font-bold text-slate-900 dark:text-white">
                Add New Client
              </h3>
              <button
                type="button"
                onClick={() => setShowAddModal(false)}
                className="text-slate-400 hover:text-slate-600 dark:hover:text-slate-200"
                aria-label="Close modal"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <form onSubmit={handleCreateClient} className="mt-4 flex flex-col gap-3">
              <div>
                <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">
                  Full Name
                </label>
                <input
                  type="text"
                  required
                  placeholder="e.g. Alex Rivera"
                  value={newClientName}
                  onChange={(e) => setNewClientName(e.target.value)}
                  className="w-full px-3 py-2 text-xs rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-indigo-500"
                />
              </div>

              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">
                    Role
                  </label>
                  <input
                    type="text"
                    placeholder="e.g. VP Design"
                    value={newClientRole}
                    onChange={(e) => setNewClientRole(e.target.value)}
                    className="w-full px-3 py-2 text-xs rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-indigo-500"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">
                    Company
                  </label>
                  <input
                    type="text"
                    placeholder="e.g. OrbitLab"
                    value={newClientCompany}
                    onChange={(e) => setNewClientCompany(e.target.value)}
                    className="w-full px-3 py-2 text-xs rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-indigo-500"
                  />
                </div>
              </div>

              <div className="grid grid-cols-3 gap-2">
                <div>
                  <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">
                    Platform
                  </label>
                  <select
                    value={newClientPlatform}
                    onChange={(e) => setNewClientPlatform(e.target.value as PlatformType)}
                    className="w-full px-2 py-2 text-xs rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-indigo-500"
                  >
                    <option value="upwork">Upwork</option>
                    <option value="freelancer">Freelancer</option>
                    <option value="fiverr">Fiverr</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">
                    Sector
                  </label>
                  <input
                    type="text"
                    value={newClientSector}
                    onChange={(e) => setNewClientSector(e.target.value)}
                    className="w-full px-2 py-2 text-xs rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-indigo-500"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">
                    Budget ($)
                  </label>
                  <input
                    type="text"
                    value={newClientBudget}
                    onChange={(e) => setNewClientBudget(e.target.value)}
                    className="w-full px-2 py-2 text-xs rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-indigo-500"
                  />
                </div>
              </div>

              <div className="mt-4 flex items-center justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setShowAddModal(false)}
                  className="px-4 py-2 text-xs font-medium rounded-lg text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-4 py-2 text-xs font-medium rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white shadow-sm"
                >
                  Save Client
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}

// Default 12 Clients based on design image
export const defaultClients: ClientItem[] = [
  {
    id: "sophie-turner",
    name: "Sophie Turner",
    role: "CEO",
    company: "UpperCode",
    avatar: "https://cdn.21st.dev/assets/mirror/9c/9ced1c5ef63093c20f8117d3e9608e51891415df51b82e616c5724ca7a11a197.jpg",
    platform: "upwork",
    sector: "UX/UI Design",
    budget: "$150",
    ringProgress: 75,
    ringGradientStart: "#818CF8",
    ringGradientEnd: "#4F46E5",
  },
  {
    id: "chloe-anderson",
    name: "Chloe Anderson",
    role: "CFO",
    company: "FinServe",
    avatar: "https://cdn.21st.dev/assets/mirror/90/90d94a5b63fd27185d1120eb3d7fb93ebc9bccf10dc83604ec6c40dd5307a366.jpg",
    platform: "freelancer",
    sector: "Branding",
    budget: "$120",
    ringProgress: 60,
    ringGradientStart: "#38BDF8",
    ringGradientEnd: "#0284C7",
  },
  {
    id: "isabella-hart",
    name: "Isabella Hart",
    role: "CTO",
    company: "TechWave",
    avatar: "https://cdn.21st.dev/assets/mirror/65/65b6d62738027e681e3ecfba444e26023af1e35520f2aebe1f94a5921afff6fd.jpg",
    platform: "upwork",
    sector: "Media",
    budget: "$75",
    ringProgress: 85,
    ringGradientStart: "#34D399",
    ringGradientEnd: "#059669",
  },
  {
    id: "samuel-thompson",
    name: "Samuel Thompson",
    role: "CMO",
    company: "BrandLift",
    avatar: "https://cdn.21st.dev/assets/mirror/a0/a029883610eb73db1ed629964fd906ee0216ff98747c5bb23e8ca36fe4b4cbfc.jpg",
    platform: "freelancer",
    sector: "Branding",
    budget: "$200",
    ringProgress: 65,
    ringGradientStart: "#C084FC",
    ringGradientEnd: "#7E22CE",
  },
  {
    id: "michael-anderson",
    name: "Michael Anderson",
    role: "COO",
    company: "OpsMaster",
    avatar: "https://cdn.21st.dev/assets/mirror/07/07525d863eeac294677bf80bf2bc90040aabe4362ebcca0902e850f8ee0b3b82.jpg",
    platform: "upwork",
    sector: "Media",
    budget: "$90",
    ringProgress: 70,
    ringGradientStart: "#FB923C",
    ringGradientEnd: "#EA580C",
  },
  {
    id: "david-johnson",
    name: "David Johnson",
    role: "CIO",
    company: "DataSphere",
    avatar: "https://cdn.21st.dev/assets/mirror/43/43761f11ee7c454116a1b94209b09bc26ba7efe9557bebd8c166c8a3f1d21695.jpg",
    platform: "fiverr",
    sector: "Branding",
    budget: "$250",
    ringProgress: 80,
    ringGradientStart: "#F87171",
    ringGradientEnd: "#DC2626",
  },
  {
    id: "madeline-brooks",
    name: "Madeline Brooks",
    role: "CSO",
    company: "SecureNet",
    avatar: "https://cdn.21st.dev/assets/mirror/fe/fe3e65374b2778052bb303c6e863d8bc2df39586f487c0747e0d627d118191f7.jpg",
    platform: "freelancer",
    sector: "Media",
    budget: "$180",
    ringProgress: 75,
    ringGradientStart: "#818CF8",
    ringGradientEnd: "#3B82F6",
  },
  {
    id: "christopher-brown",
    name: "Christopher Brown",
    role: "CHRO",
    company: "PeopleFirst",
    avatar: "https://cdn.21st.dev/assets/mirror/f0/f02759b1ad0598741f392b221c2630775fa27f4e18f80058fb40661a14d61250.jpg",
    platform: "upwork",
    sector: "UX/UI Design",
    budget: "$60",
    ringProgress: 55,
    ringGradientStart: "#4ADE80",
    ringGradientEnd: "#16A34A",
  },
  {
    id: "james-wilson",
    name: "James Wilson",
    role: "CPO",
    company: "ProductForge",
    avatar: "https://cdn.21st.dev/assets/mirror/d6/d6b898d494e994f99214e80acca91fc0b60300029414b9925025bb35d3fe4f08.jpg",
    platform: "freelancer",
    sector: "Branding",
    budget: "$110",
    ringProgress: 90,
    ringGradientStart: "#38BDF8",
    ringGradientEnd: "#6366F1",
    starred: true,
  },
  {
    id: "daniel-martinez",
    name: "Daniel Martinez",
    role: "CDO",
    company: "DigitalNest",
    avatar: "https://cdn.21st.dev/assets/mirror/0c/0ce8f40661002d37bcc9bf1e65df5cbeb71dad8f4988af009575830ab310829a.jpg",
    platform: "upwork",
    sector: "Media",
    budget: "$230",
    ringProgress: 70,
    ringGradientStart: "#2DD4BF",
    ringGradientEnd: "#0284C7",
  },
  {
    id: "victoria-lane",
    name: "Victoria Lane",
    role: "CLO",
    company: "LegalWise",
    avatar: "https://cdn.21st.dev/assets/mirror/06/06c0cb927deab47461753ab0d7a24da75ef83297e0a513b5bcb5dd22561a95bb.jpg",
    platform: "fiverr",
    sector: "Branding",
    budget: "$140",
    ringProgress: 85,
    ringGradientStart: "#F59E0B",
    ringGradientEnd: "#9333EA",
  },
  {
    id: "matthew-garcia",
    name: "Matthew Garcia",
    role: "CVO",
    company: "VisionaryCorp",
    avatar: "https://cdn.21st.dev/assets/mirror/ce/cec731c40802670e2a291391edf91fc27fe572e42b040fe209f8cb96779a2275.jpg",
    platform: "freelancer",
    sector: "UX/UI Design",
    budget: "$100",
    ringProgress: 65,
    ringGradientStart: "#60A5FA",
    ringGradientEnd: "#4338CA",
  },
];

export const defaultAgreements: AgreementsOverviewData = {
  signedContracts: 9,
  ongoingNegotiations: 5,
};

export const defaultSources: ClientsSourceData = {
  upwork: 7,
  freelancer: 5,
  fiverr: 2,
  insightText: "Pay attention to Fiverr, where the fewest orders come from: optimize your profile to fix this.",
};

export const defaultQuickActions: CopilotQuickAction[] = [
  {
    id: "rel",
    label: "Improve Relationships",
    icon: "heart",
    prompt: "How can I improve relationships with my ongoing contract clients?",
  },
  {
    id: "find",
    label: "Find new Clients",
    icon: "smile",
    prompt: "Recommend strategies to find high-budget clients this month.",
  },
];

export default ClientManagementHub;


demo.tsx
"use client";

import { useState, useEffect } from "react";
import ClientManagementHub, {
  defaultClients,
  defaultAgreements,
  defaultSources,
  defaultQuickActions,
  ClientItem,
} from "@/components/ui/client-management-hub";
import { Moon, Sun, ArrowUpRight } from "lucide-react";

export default function ClientManagementHubDemo() {
  const [theme, setTheme] = useState<"light" | "dark">("light");

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const themeParam = params.get("theme");
    if (themeParam === "dark") {
      setTheme("dark");
      document.documentElement.classList.add("dark");
    } else {
      setTheme("light");
      document.documentElement.classList.remove("dark");
    }
  }, []);

  const toggleTheme = () => {
    const nextTheme = theme === "light" ? "dark" : "light";
    setTheme(nextTheme);
    if (nextTheme === "dark") {
      document.documentElement.classList.add("dark");
    } else {
      document.documentElement.classList.remove("dark");
    }
  };

  const handleClientSelected = (client: ClientItem) => {
    console.log("Selected client:", client.name);
  };

  return (
    <div
      className={`relative min-h-screen w-full bg-[#EDEAF7] dark:bg-[#0A0B14] text-slate-800 dark:text-slate-100 flex flex-col justify-between p-3 sm:p-6 lg:p-8 transition-colors duration-300 overflow-hidden ${
        theme === "dark" ? "dark" : ""
      }`}
    >
      {/* Subtle Background Pattern Dots */}
      <div className="absolute inset-0 pointer-events-none opacity-40 dark:opacity-20 bg-[radial-gradient(#818cf8_1px,transparent_1px)] [background-size:24px_24px]" />

      {/* Top Bar with Referral and Theme Toggle */}
      <div className="relative z-10 w-full max-w-7xl mx-auto flex items-center justify-between pb-4">
        {/* Referral Badge */}
        <a
          href="https://21st.dev/@wrapcoders?ref=mdruhulhasan"
          target="_blank"
          rel="noopener noreferrer"
          className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full text-xs font-semibold bg-white/85 dark:bg-slate-800/85 border border-purple-200/70 dark:border-slate-700/60 text-indigo-700 dark:text-indigo-300 shadow-sm hover:shadow hover:bg-white dark:hover:bg-slate-800 transition-all"
        >
          <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse" />
          <span>LoopAI Hub on 21st.dev</span>
          <ArrowUpRight className="w-3.5 h-3.5 opacity-70" />
        </a>

        {/* Theme Toggle Button */}
        <button
          type="button"
          onClick={toggleTheme}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-medium bg-white/85 dark:bg-slate-800/85 border border-slate-200/80 dark:border-slate-700/80 text-slate-700 dark:text-slate-200 shadow-sm hover:bg-white dark:hover:bg-slate-800 transition-all cursor-pointer"
          aria-label="Toggle light/dark theme"
        >
          {theme === "light" ? (
            <>
              <Moon className="w-3.5 h-3.5" />
              <span>Dark Mode</span>
            </>
          ) : (
            <>
              <Sun className="w-3.5 h-3.5" />
              <span>Light Mode</span>
            </>
          )}
        </button>
      </div>

      {/* Main Component Canvas */}
      <main className="relative z-10 w-full flex justify-center py-2">
        <ClientManagementHub
          brandName="LoopAI"
          clients={defaultClients}
          agreements={defaultAgreements}
          clientSources={defaultSources}
          quickActions={defaultQuickActions}
          referralUrl="https://21st.dev/@wrapcoders?ref=mdruhulhasan"
          onSelectClient={handleClientSelected}
        />
      </main>

      {/* Bottom Footer with Referral Link */}
      <footer className="relative z-10 w-full max-w-7xl mx-auto pt-6 pb-2 flex flex-col sm:flex-row items-center justify-between text-xs text-slate-500 dark:text-slate-400 border-t border-purple-200/50 dark:border-slate-800/60 mt-4">
        <div className="flex items-center gap-2">
          <span>LoopAI Client Management Hub</span>
          <span>•</span>
          <span>Crafted for modern SaaS teams</span>
        </div>
        <div className="mt-2 sm:mt-0 flex items-center gap-3">
          <a
            href="https://21st.dev/@wrapcoders?ref=mdruhulhasan"
            target="_blank"
            rel="noopener noreferrer"
            className="hover:text-purple-600 dark:hover:text-purple-400 transition-colors inline-flex items-center gap-1 font-medium"
          >
            <span>Explore 21st.dev components</span>
            <ArrowUpRight className="w-3 h-3" />
          </a>
        </div>
      </footer>
    </div>
  );
}

```

Install NPM dependencies:
```bash
lucide-react
```

Implementation Guidelines
 1. Analyze the component structure and identify all required dependencies
 2. Review the component's argumens and state
 3. Identify any required context providers or hooks and install them
 4. Questions to Ask
 - What data/props will be passed to this component?
 - Are there any specific state management requirements?
 - Are there any required assets (images, icons, etc.)?
 - What is the expected responsive behavior?
 - What is the best place to use this component in the app?

Steps to integrate
 0. Copy paste all the code above in the correct directories
 1. Install external dependencies
 2. Fill image assets with Unsplash stock images you know exist
 3. Use lucide-react icons for svgs or logos if component requires them
