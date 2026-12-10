import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query"
import {
  listApplications,
  generateAll,
  generateOne,
  getGenerateStatus,
  openFolder,
  deleteApplication,
  listJobs,
} from "../api"
import { FolderOpen, AlertCircle, CheckCircle, RefreshCw, Clock, Zap, Trash2 } from "lucide-react"
import type { Application } from "../api"

function StatusBadge({ status }: { status: Application["status"] }) {
  const styles: Record<string, string> = {
    queued: "bg-yellow-100 text-yellow-800",
    generating: "bg-blue-100 text-blue-800",
    ready: "bg-green-100 text-green-800",
    failed: "bg-red-100 text-red-700",
  }
  const icons: Record<string, typeof Clock> = {
    queued: Clock,
    generating: RefreshCw,
    ready: CheckCircle,
    failed: AlertCircle,
  }
  const Icon = icons[status]
  return (
    <span className={`inline-flex items-center gap-1 text-xs px-2 py-0.5 rounded-full font-medium ${styles[status]}`}>
      <Icon size={11} />
      {status}
    </span>
  )
}

export function Applications() {
  const queryClient = useQueryClient()

  const { data: applications = [] } = useQuery({
    queryKey: ["applications"],
    queryFn: () => listApplications().then((r) => r.data),
    refetchInterval: 3000,
  })

  const { data: genStatus } = useQuery({
    queryKey: ["generateStatus"],
    queryFn: () => getGenerateStatus().then((r) => r.data),
    refetchInterval: 2000,
  })

  const { data: jobs = [] } = useQuery({
    queryKey: ["jobs"],
    queryFn: () => listJobs().then((r) => r.data),
  })

  const approvedCount = jobs.filter((j) => j.status === "approved").length

  const { mutate: startGenerateAll, isPending: startingAll } = useMutation({
    mutationFn: () => generateAll(),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["applications"] }),
  })

  const { mutate: generateSingle } = useMutation({
    mutationFn: (jobId: number) => generateOne(jobId),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["applications"] }),
  })

  const { mutate: open } = useMutation({
    mutationFn: openFolder,
  })

  const { mutate: remove } = useMutation({
    mutationFn: deleteApplication,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["applications"] }),
  })

  const jobTitle = (jobId: number) => {
    const j = jobs.find((j) => j.id === jobId)
    return j ? `${j.title} @ ${j.company}` : `Job #${jobId}`
  }

  const isRunning = genStatus?.running ?? false
  const readyCount = applications.filter((a) => a.status === "ready").length

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <div>
          <h2 className="text-2xl font-bold text-gray-900">Documents</h2>
          <p className="text-gray-500 text-sm mt-0.5">
            {approvedCount} job{approvedCount !== 1 ? "s" : ""} approved —{" "}
            {readyCount} document package{readyCount !== 1 ? "s" : ""} ready
          </p>
        </div>
        <button
          onClick={() => startGenerateAll()}
          disabled={startingAll || isRunning || approvedCount === 0}
          className="flex items-center gap-2 bg-indigo-600 text-white px-4 py-2 rounded-lg text-sm font-medium hover:bg-indigo-700 disabled:opacity-60 transition-colors"
        >
          <Zap size={15} />
          {isRunning ? "Generating..." : `Generate Docs for ${approvedCount} Jobs`}
        </button>
      </div>

      {isRunning && genStatus && (
        <div className="bg-indigo-50 border border-indigo-200 rounded-lg px-4 py-3 mb-4 text-sm text-indigo-800 space-y-1">
          <div className="flex items-center justify-between">
            <p className="font-medium">{genStatus.message}</p>
            <span className="text-xs text-indigo-500">
              {genStatus.done}/{genStatus.total}
            </span>
          </div>
          {genStatus.current_job && (
            <p className="text-indigo-600">Writing: {genStatus.current_job}</p>
          )}
        </div>
      )}

      {!isRunning && genStatus?.message && (
        <div className="bg-green-50 border border-green-200 rounded-lg px-4 py-3 mb-4 text-sm text-green-800">
          {genStatus.message}
        </div>
      )}

      {applications.length === 0 ? (
        <div className="text-center py-16 text-gray-400">
          <span className="text-4xl block mb-3">📂</span>
          <p className="font-medium">No document packages yet</p>
          <p className="text-sm mt-1">Approve jobs on the Jobs page, then click Generate Docs</p>
        </div>
      ) : (
        <div className="space-y-3">
          {applications.map((app) => (
            <div
              key={app.id}
              className="bg-white border border-gray-200 rounded-lg px-4 py-3"
            >
              <div className="flex items-start justify-between gap-3">
                <div className="min-w-0 flex-1">
                  <p className="font-medium text-gray-900 text-sm">{jobTitle(app.job_id)}</p>
                  <p className="text-xs text-gray-400 mt-0.5">
                    Created {new Date(app.created_at).toLocaleDateString()}
                  </p>
                  {app.documents_folder && (
                    <p className="text-xs text-gray-500 mt-1 font-mono truncate">
                      {app.documents_folder}
                    </p>
                  )}
                  {app.error_message && (
                    <p className="text-xs text-red-600 mt-1 bg-red-50 px-2 py-1 rounded">
                      {app.error_message}
                    </p>
                  )}
                </div>
                <div className="flex items-center gap-2 shrink-0">
                  <StatusBadge status={app.status} />
                  {app.status === "ready" && (
                    <button
                      onClick={() => open(app.id)}
                      title="Open in Finder"
                      className="text-indigo-600 hover:text-indigo-800 transition-colors"
                    >
                      <FolderOpen size={16} />
                    </button>
                  )}
                  {app.status === "failed" && (
                    <button
                      onClick={() => generateSingle(app.job_id)}
                      className="text-xs text-blue-600 hover:underline"
                    >
                      Retry
                    </button>
                  )}
                  <button
                    onClick={() => remove(app.id)}
                    title="Delete"
                    className="text-gray-300 hover:text-red-500 transition-colors"
                  >
                    <Trash2 size={14} />
                  </button>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
