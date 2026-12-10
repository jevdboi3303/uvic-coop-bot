import { useState, useEffect } from "react"
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query"
import { getProfile, saveProfile, uploadResume, uploadTranscript } from "../api"
import { Upload, CheckCircle } from "lucide-react"
import type { Profile as ProfileType } from "../api"

type ProfileForm = Omit<ProfileType, "id" | "resume_filename" | "transcript_filename">

const DEFAULT_FORM: ProfileForm = {
  full_name: "",
  email: "",
  program: "Computer Science (BSc)",
  year: "2",
  skills: [],
  summary: "",
  raw_resume_text: "",
  uvic_username: "",
}

export function Profile() {
  const queryClient = useQueryClient()
  const [form, setForm] = useState<ProfileForm>(DEFAULT_FORM)
  const [skillsInput, setSkillsInput] = useState("")
  const [saved, setSaved] = useState(false)

  const { data: profile } = useQuery({
    queryKey: ["profile"],
    queryFn: () => getProfile().then((r) => r.data),
  })

  useEffect(() => {
    if (profile) {
      setForm({
        full_name: profile.full_name,
        email: profile.email,
        program: profile.program,
        year: profile.year,
        skills: profile.skills,
        summary: profile.summary,
        raw_resume_text: profile.raw_resume_text,
        uvic_username: profile.uvic_username,
      })
      setSkillsInput(profile.skills.join(", "))
    }
  }, [profile])

  const { mutate: save, isPending: saving } = useMutation({
    mutationFn: () =>
      saveProfile({ ...form, skills: skillsInput.split(",").map((s) => s.trim()).filter(Boolean) }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["profile"] })
      setSaved(true)
      setTimeout(() => setSaved(false), 2500)
    },
  })

  const [uploadError, setUploadError] = useState<string | null>(null)

  const { mutate: uploadRes } = useMutation({
    mutationFn: (file: File) => uploadResume(file),
    onSuccess: () => {
      setUploadError(null)
      queryClient.invalidateQueries({ queryKey: ["profile"] })
    },
    onError: (e: unknown) => {
      const msg = (e as { response?: { data?: { detail?: string } } })?.response?.data?.detail
      setUploadError(msg ?? "Upload failed")
    },
  })
  const { mutate: uploadTr } = useMutation({
    mutationFn: (file: File) => uploadTranscript(file),
    onSuccess: () => {
      setUploadError(null)
      queryClient.invalidateQueries({ queryKey: ["profile"] })
    },
    onError: (e: unknown) => {
      const msg = (e as { response?: { data?: { detail?: string } } })?.response?.data?.detail
      setUploadError(msg ?? "Upload failed")
    },
  })

  function field(key: keyof ProfileForm) {
    return {
      value: form[key] as string,
      onChange: (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>) =>
        setForm({ ...form, [key]: e.target.value }),
    }
  }

  const inputClass = "w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-uvic-blue"
  const labelClass = "block text-sm font-medium text-gray-700 mb-1"

  return (
    <div>
      <div className="mb-6">
        <h2 className="text-2xl font-bold text-gray-900">Your Profile</h2>
        <p className="text-gray-500 text-sm mt-0.5">
          This information is used to generate cover letters and auto-fill applications
        </p>
      </div>

      <div className="bg-white rounded-xl border border-gray-200 p-6 space-y-5">
        {/* Basic info */}
        <div className="grid grid-cols-2 gap-4">
          <div>
            <label className={labelClass}>Full Name</label>
            <input className={inputClass} placeholder="Rajesh Kumar" {...field("full_name")} />
          </div>
          <div>
            <label className={labelClass}>Email</label>
            <input className={inputClass} placeholder="v00xxxxxx@uvic.ca" {...field("email")} />
          </div>
          <div>
            <label className={labelClass}>UVic NetLink ID</label>
            <input className={inputClass} placeholder="v00xxxxxx" {...field("uvic_username")} />
          </div>
          <div>
            <label className={labelClass}>Year</label>
            <select className={inputClass} {...field("year")}>
              {["1", "2", "3", "4"].map((y) => (
                <option key={y} value={y}>Year {y}</option>
              ))}
            </select>
          </div>
        </div>

        <div>
          <label className={labelClass}>Program</label>
          <input className={inputClass} {...field("program")} />
        </div>

        {/* Skills */}
        <div>
          <label className={labelClass}>Skills (comma-separated)</label>
          <input
            className={inputClass}
            placeholder="Python, React, TypeScript, SQL, Git, Machine Learning..."
            value={skillsInput}
            onChange={(e) => setSkillsInput(e.target.value)}
          />
        </div>

        {/* Summary */}
        <div>
          <label className={labelClass}>Professional Summary</label>
          <textarea
            className={`${inputClass} resize-none`}
            rows={3}
            placeholder="2-3 sentences about your background, interests, and what kind of co-op you're looking for..."
            {...field("summary")}
          />
        </div>

        {/* Resume text */}
        <div>
          <label className={labelClass}>Resume / LinkedIn Content</label>
          <p className="text-xs text-gray-400 mb-2">
            Paste your resume text or LinkedIn summary here — used as context for cover letter generation
          </p>
          <textarea
            className={`${inputClass} resize-y font-mono text-xs`}
            rows={10}
            placeholder="Paste your resume content here..."
            {...field("raw_resume_text")}
          />
        </div>

        <button
          onClick={() => save()}
          disabled={saving}
          className="bg-uvic-blue text-white px-6 py-2 rounded-lg text-sm font-medium hover:bg-blue-800 disabled:opacity-60 transition-colors flex items-center gap-2"
        >
          {saved && <CheckCircle size={15} />}
          {saved ? "Saved!" : saving ? "Saving..." : "Save Profile"}
        </button>
      </div>

      {/* File uploads */}
      <div className="bg-white rounded-xl border border-gray-200 p-6 mt-4 space-y-4">
        <h3 className="font-semibold text-gray-900">Documents</h3>

        {uploadError && (
          <p className="text-sm text-red-600 bg-red-50 border border-red-200 rounded-lg px-3 py-2">
            {uploadError}
          </p>
        )}

        <FileUpload
          label="Resume (PDF)"
          accept=".pdf"
          currentFile={profile?.resume_filename}
          onUpload={(f) => uploadRes(f)}
        />
        <FileUpload
          label="Transcript (PDF)"
          accept=".pdf"
          currentFile={profile?.transcript_filename}
          onUpload={(f) => uploadTr(f)}
        />
      </div>
    </div>
  )
}

function FileUpload({
  label,
  accept,
  currentFile,
  onUpload,
}: {
  label: string
  accept: string
  currentFile?: string | null
  onUpload: (file: File) => void
}) {
  return (
    <div>
      <p className="text-sm font-medium text-gray-700 mb-1">{label}</p>
      {currentFile && (
        <p className="text-xs text-green-600 mb-2 flex items-center gap-1">
          <CheckCircle size={12} />
          {currentFile.split("/").pop()}
        </p>
      )}
      <label className="flex items-center gap-2 cursor-pointer border border-dashed border-gray-300 rounded-lg px-4 py-3 hover:border-uvic-blue hover:bg-blue-50 transition-colors w-fit">
        <Upload size={15} className="text-gray-400" />
        <span className="text-sm text-gray-500">{currentFile ? "Replace" : "Upload"} {label}</span>
        <input
          type="file"
          accept={accept}
          className="hidden"
          onChange={(e) => e.target.files?.[0] && onUpload(e.target.files[0])}
        />
      </label>
    </div>
  )
}
