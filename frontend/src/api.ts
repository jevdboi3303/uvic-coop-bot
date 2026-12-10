import axios from "axios"

const BASE = "http://localhost:8000"
export const api = axios.create({ baseURL: BASE })

export interface Profile {
  id: number
  full_name: string
  email: string
  program: string
  year: string
  skills: string[]
  summary: string
  raw_resume_text: string
  uvic_username: string
  resume_filename: string | null
  transcript_filename: string | null
}

export interface Job {
  id: number
  portal_id: string
  title: string
  company: string
  location: string
  pay: string
  description: string
  requirements: string
  deadline: string
  work_term: string
  url: string
  status: "pending" | "approved" | "rejected" | "applied" | "error"
  scraped_at: string
}

export interface Application {
  id: number
  job_id: number
  portal_job_id: string
  cover_letter_filename: string | null
  documents_folder: string | null
  status: "queued" | "generating" | "ready" | "failed"
  error_message: string | null
  created_at: string
}

export interface ScrapeStatus {
  running: boolean
  message: string
  count: number
}

export interface GenerateStatus {
  running: boolean
  message: string
  current_job: string
  done: number
  total: number
}

// Profile
export const getProfile = () => api.get<Profile | null>("/api/profile")
export const saveProfile = (data: Omit<Profile, "id" | "resume_filename" | "transcript_filename">) =>
  api.post<Profile>("/api/profile", data)
export const uploadResume = (file: File) => {
  const form = new FormData()
  form.append("file", file)
  return api.post("/api/profile/resume", form)
}
export const uploadTranscript = (file: File) => {
  const form = new FormData()
  form.append("file", file)
  return api.post("/api/profile/transcript", form)
}

// Jobs
export const listJobs = (status?: string) =>
  api.get<Job[]>("/api/jobs", { params: status ? { status } : {} })
export const getJob = (id: number) => api.get<Job>(`/api/jobs/${id}`)
export const updateJobStatus = (id: number, status: string) =>
  api.patch<Job>(`/api/jobs/${id}`, { status })
export const triggerScrape = () => api.post("/api/jobs/scrape")
export const getScrapeStatus = () => api.get<ScrapeStatus>("/api/jobs/scrape/status")

// Applications
export const listApplications = () => api.get<Application[]>("/api/applications")
export const generateAll = (model = "llama3.2:3b") =>
  api.post("/api/applications/generate-all", null, { params: { model } })
export const generateOne = (job_id: number, model = "llama3.2:3b") =>
  api.post<Application>("/api/applications/generate-one", { job_id, model })
export const getGenerateStatus = () => api.get<GenerateStatus>("/api/applications/generate/status")
export const openFolder = (id: number) => api.post(`/api/applications/${id}/open-folder`)
export const deleteApplication = (id: number) => api.delete(`/api/applications/${id}`)

// Misc
export const getOllamaModels = () => api.get<{ models: string[] }>("/api/ollama/models")
