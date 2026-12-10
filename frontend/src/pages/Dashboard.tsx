import { useQuery } from "@tanstack/react-query"
import { listJobs, listApplications, getProfile } from "../api"
import { Briefcase, CheckCircle, XCircle, Clock, AlertCircle } from "lucide-react"
import { Link } from "react-router-dom"

function StatCard({
  icon: Icon,
  label,
  value,
  color,
}: {
  icon: typeof Briefcase
  label: string
  value: number
  color: string
}) {
  return (
    <div className="bg-white rounded-xl border border-gray-200 p-5 flex items-center gap-4">
      <div className={`p-3 rounded-lg ${color}`}>
        <Icon size={20} className="text-white" />
      </div>
      <div>
        <p className="text-2xl font-bold text-gray-900">{value}</p>
        <p className="text-sm text-gray-500">{label}</p>
      </div>
    </div>
  )
}

export function Dashboard() {
  const { data: jobs = [] } = useQuery({ queryKey: ["jobs"], queryFn: () => listJobs().then((r) => r.data) })
  const { data: applications = [] } = useQuery({
    queryKey: ["applications"],
    queryFn: () => listApplications().then((r) => r.data),
  })
  const { data: profile } = useQuery({ queryKey: ["profile"], queryFn: () => getProfile().then((r) => r.data) })

  const stats = {
    pending: jobs.filter((j) => j.status === "pending").length,
    approved: jobs.filter((j) => j.status === "approved").length,
    rejected: jobs.filter((j) => j.status === "rejected").length,
    applied: jobs.filter((j) => j.status === "applied").length,
    submitted: applications.filter((a) => a.status === "submitted").length,
    failed: applications.filter((a) => a.status === "failed").length,
  }

  return (
    <div>
      <div className="mb-6">
        <h2 className="text-2xl font-bold text-gray-900">Dashboard</h2>
        <p className="text-gray-500 mt-1">
          {profile ? (
            <>Welcome, {profile.full_name} · {profile.program}</>
          ) : (
            <>
              <Link to="/profile" className="text-uvic-blue hover:underline font-medium">
                Set up your profile
              </Link>{" "}
              to get started
            </>
          )}
        </p>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-3 gap-4 mb-8">
        <StatCard icon={Clock} label="Pending Review" value={stats.pending} color="bg-yellow-500" />
        <StatCard icon={CheckCircle} label="Approved" value={stats.approved} color="bg-green-500" />
        <StatCard icon={XCircle} label="Rejected" value={stats.rejected} color="bg-red-400" />
        <StatCard icon={Briefcase} label="Applied" value={stats.applied} color="bg-uvic-blue" />
        <StatCard icon={CheckCircle} label="Submitted" value={stats.submitted} color="bg-emerald-600" />
        <StatCard icon={AlertCircle} label="Failed" value={stats.failed} color="bg-orange-500" />
      </div>

      <div className="bg-white rounded-xl border border-gray-200 p-6">
        <h3 className="font-semibold text-gray-900 mb-3">Quick Actions</h3>
        <div className="flex flex-wrap gap-3">
          <Link
            to="/jobs"
            className="bg-uvic-blue text-white px-4 py-2 rounded-lg text-sm font-medium hover:bg-blue-800 transition-colors"
          >
            Browse &amp; Scrape Jobs
          </Link>
          <Link
            to="/applications"
            className="bg-green-600 text-white px-4 py-2 rounded-lg text-sm font-medium hover:bg-green-700 transition-colors"
          >
            Submit Applications
          </Link>
          <Link
            to="/profile"
            className="border border-gray-300 text-gray-700 px-4 py-2 rounded-lg text-sm font-medium hover:bg-gray-50 transition-colors"
          >
            Edit Profile
          </Link>
        </div>
      </div>
    </div>
  )
}
