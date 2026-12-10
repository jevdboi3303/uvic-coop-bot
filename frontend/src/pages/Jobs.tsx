import { useState, useEffect } from "react"
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query"
import { listJobs, updateJobStatus, triggerScrape, getScrapeStatus } from "../api"
import { CheckCircle, XCircle, RefreshCw, ExternalLink, ChevronDown, ChevronUp } from "lucide-react"
import type { Job } from "../api"

type Filter = "all" | "pending" | "approved" | "rejected" | "applied"

function StatusBadge({ status }: { status: Job["status"] }) {
  const styles: Record<string, string> = {
    pending: "bg-yellow-100 text-yellow-800",
    approved: "bg-green-100 text-green-800",
    rejected: "bg-red-100 text-red-700",
    applied: "bg-blue-100 text-blue-800",
    error: "bg-orange-100 text-orange-800",
  }
  return (
    <span className={`text-xs px-2 py-0.5 rounded-full font-medium ${styles[status] ?? "bg-gray-100 text-gray-700"}`}>
      {status}
    </span>
  )
}

function JobRow({ job }: { job: Job }) {
  const [expanded, setExpanded] = useState(false)
  const queryClient = useQueryClient()

  const { mutate: approve, isPending: approving } = useMutation({
    mutationFn: () => updateJobStatus(job.id, "approved"),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["jobs"] }),
  })
  const { mutate: reject, isPending: rejecting } = useMutation({
    mutationFn: () => updateJobStatus(job.id, "rejected"),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["jobs"] }),
  })

  return (
    <div className="border border-gray-200 rounded-lg bg-white mb-3 overflow-hidden">
      <div
        className="flex items-start gap-3 px-4 py-3 cursor-pointer hover:bg-gray-50 transition-colors"
        onClick={() => setExpanded(!expanded)}
      >
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 flex-wrap">
            <span className="font-medium text-gray-900">{job.title}</span>
            <StatusBadge status={job.status} />
          </div>
          <p className="text-sm text-gray-500 mt-0.5">
            {job.company}
            {job.location && ` · ${job.location}`}
            {job.pay && ` · ${job.pay}`}
            {job.deadline && ` · Due: ${job.deadline}`}
          </p>
        </div>
        <div className="flex items-center gap-2 shrink-0">
          {job.status === "pending" && (
            <>
              <button
                onClick={(e) => { e.stopPropagation(); approve() }}
                disabled={approving}
                className="p-1.5 text-green-600 hover:bg-green-50 rounded transition-colors"
                title="Approve"
              >
                <CheckCircle size={18} />
              </button>
              <button
                onClick={(e) => { e.stopPropagation(); reject() }}
                disabled={rejecting}
                className="p-1.5 text-red-500 hover:bg-red-50 rounded transition-colors"
                title="Reject"
              >
                <XCircle size={18} />
              </button>
            </>
          )}
          <a
            href={job.url}
            target="_blank"
            rel="noopener noreferrer"
            onClick={(e) => e.stopPropagation()}
            className="p-1.5 text-gray-400 hover:text-gray-600 rounded"
            title="Open in portal"
          >
            <ExternalLink size={16} />
          </a>
          {expanded ? <ChevronUp size={16} className="text-gray-400" /> : <ChevronDown size={16} className="text-gray-400" />}
        </div>
      </div>

      {expanded && (
        <div className="px-4 pb-4 border-t border-gray-100 pt-3 space-y-3">
          {job.description && (
            <div>
              <p className="text-xs font-semibold text-gray-500 uppercase mb-1">Description</p>
              <p className="text-sm text-gray-700 whitespace-pre-line line-clamp-6">{job.description}</p>
            </div>
          )}
          {job.requirements && (
            <div>
              <p className="text-xs font-semibold text-gray-500 uppercase mb-1">Requirements</p>
              <p className="text-sm text-gray-700 whitespace-pre-line line-clamp-4">{job.requirements}</p>
            </div>
          )}
          {job.status === "rejected" && (
            <button
              onClick={() => approve()}
              className="text-xs text-green-600 hover:underline"
            >
              Undo — Move to Approved
            </button>
          )}
        </div>
      )}
    </div>
  )
}

export function Jobs() {
  const [filter, setFilter] = useState<Filter>("all")
  const [polling, setPolling] = useState(false)
  const queryClient = useQueryClient()

  const { data: jobs = [], isLoading } = useQuery({
    queryKey: ["jobs", filter],
    queryFn: () => listJobs(filter === "all" ? undefined : filter).then((r) => r.data),
    refetchInterval: polling ? 3000 : false,
  })

  const { data: scrapeStatus } = useQuery({
    queryKey: ["scrapeStatus"],
    queryFn: () => getScrapeStatus().then((r) => r.data),
    refetchInterval: 2000,
  })

  const { mutate: scrape, isPending: scraping } = useMutation({
    mutationFn: triggerScrape,
    onSuccess: () => {
      setPolling(true)
      queryClient.invalidateQueries({ queryKey: ["jobs"] })
    },
  })

  useEffect(() => {
    if (scrapeStatus && !scrapeStatus.running && polling) {
      setPolling(false)
      queryClient.invalidateQueries({ queryKey: ["jobs"] })
    }
  }, [scrapeStatus?.running, polling, queryClient])

  const FILTERS: Filter[] = ["all", "pending", "approved", "rejected", "applied"]

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <div>
          <h2 className="text-2xl font-bold text-gray-900">Jobs</h2>
          <p className="text-gray-500 text-sm mt-0.5">
            {jobs.length} job{jobs.length !== 1 ? "s" : ""} · Approve the ones you want to apply to
          </p>
        </div>
        <button
          onClick={() => scrape()}
          disabled={scraping || scrapeStatus?.running}
          className="flex items-center gap-2 bg-uvic-blue text-white px-4 py-2 rounded-lg text-sm font-medium hover:bg-blue-800 disabled:opacity-60 transition-colors"
        >
          <RefreshCw size={15} className={scrapeStatus?.running ? "animate-spin" : ""} />
          {scrapeStatus?.running ? "Scraping..." : "Scrape Portal"}
        </button>
      </div>

      {scrapeStatus?.running && (
        <div className="bg-blue-50 border border-blue-200 rounded-lg px-4 py-3 mb-4 text-sm text-blue-800">
          {scrapeStatus.message}
        </div>
      )}
      {scrapeStatus && !scrapeStatus.running && scrapeStatus.message && (
        <div className="bg-green-50 border border-green-200 rounded-lg px-4 py-3 mb-4 text-sm text-green-800">
          {scrapeStatus.message}
        </div>
      )}

      <div className="flex gap-2 mb-4">
        {FILTERS.map((f) => (
          <button
            key={f}
            onClick={() => setFilter(f)}
            className={`px-3 py-1.5 rounded-full text-xs font-medium transition-colors ${
              filter === f
                ? "bg-uvic-blue text-white"
                : "bg-white border border-gray-200 text-gray-600 hover:border-gray-300"
            }`}
          >
            {f.charAt(0).toUpperCase() + f.slice(1)}
          </button>
        ))}
      </div>

      {isLoading ? (
        <p className="text-gray-400 text-sm">Loading...</p>
      ) : jobs.length === 0 ? (
        <div className="text-center py-16 text-gray-400">
          <Briefcase size={40} className="mx-auto mb-3 opacity-30" />
          <p className="font-medium">No jobs here yet</p>
          <p className="text-sm mt-1">Click "Scrape Portal" to fetch new listings</p>
        </div>
      ) : (
        jobs.map((job) => <JobRow key={job.id} job={job} />)
      )}
    </div>
  )
}

function Briefcase({ size, className }: { size: number; className: string }) {
  return <span style={{ fontSize: size }} className={className}>💼</span>
}
