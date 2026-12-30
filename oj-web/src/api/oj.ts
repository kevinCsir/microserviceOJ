import axios from 'axios'
import { useAuthStore } from '../stores/auth'

const api = axios.create({ baseURL: '/api', timeout: 15000 })

export interface Credentials {
  user_name: string
  password: string
}

export interface Account {
  user_id: number
  user_name: string
  is_admin: boolean
  display_name: string
  avatar: string
}

export interface ProfileFields {
  display_name: string
  signature: string
  birthday: string
  avatar: string
}

export interface Profile extends Account, ProfileFields {
  created_at: string
}

export interface Activity {
  start: string
  end: string
  days: { date: string; count: number }[]
  total: number
  active_days: number
  longest_streak: number
  solved: number
  recent: Pick<Problem, 'task_id' | 'task_name' | 'created_at'>[]
}

export interface AdminProblem {
  difficulty: number | null
  contest_id: number | null
  contest_name: string | null
  task_id: number
  task_name: string
  submitter_count: number
  submission_count: number
  accepted_user_count: number
  accepted_count: number
  judged_count: number
}

export interface NewProblem {
  difficulty: number | null
  task_name: string
  description: string
  tests: { input: string; output: string }[]
}

export interface AdminProblemDetail extends NewProblem {
  contest_id: number | null
  task_id: number
}

export interface Problem {
  difficulty: number | null
  task_id: number
  task_name: string
  created_at: string
}

export interface ProblemDetail extends Omit<Problem, 'created_at'> {
  contest_id: number | null
  description: string
  seconds_to_end: number | null
  test_count: number
}

export interface Submission {
  record_id: number
  user_id: number
  task_id: number
  status: 'QUEUED' | 'JUDGING' | 'SUCCESS' | 'ERROR'
  result: string | null
  created_at: string
  started_at: string | null
  finished_at: string | null
}

export interface SubmissionDetail extends Submission {
  record_info: { index: number; result: string }[]
}

interface SubmissionList {
  items: Submission[]
  total: number
  page: number
  page_size: number
}

interface SubmissionFilters {
  user_id?: number
  task_id?: number
  status?: Submission['status']
  result?: string
  page_size?: number
}

function sessionHeaders() {
  const { token } = useAuthStore()
  return token ? { Authorization: `Bearer ${token}` } : {}
}

api.interceptors.response.use(undefined, (error: unknown) => {
  if (axios.isAxiosError(error) && error.response?.status === 401) {
    const auth = useAuthStore()
    if (
      auth.token &&
      error.config?.headers.get('Authorization') === `Bearer ${auth.token}`
    ) {
      auth.setToken(null)
      auth.open('login')
    }
  }
  return Promise.reject(error)
})

export function errorMessage(error: unknown) {
  if (axios.isAxiosError(error)) {
    const detail: unknown = error.response?.data?.detail
    if (typeof detail === 'string') return detail
    if (Array.isArray(detail)) return '请检查输入内容后重试'
    if (!error.response) return '无法连接到服务，请稍后重试'
  }
  return '请求失败，请稍后重试'
}

export const login = (body: Credentials, signal: AbortSignal) =>
  api
    .post<{ access_token: string }>('/auth/login', body, { signal })
    .then(({ data }) => data)

export const register = (body: Credentials, signal: AbortSignal) =>
  api.post('/auth/register', body, { signal })

export const getAccount = (signal: AbortSignal) =>
  api
    .get<Account>('/auth/me', { headers: sessionHeaders(), signal })
    .then(({ data }) => data)

export const getProfile = (signal: AbortSignal) =>
  api
    .get<Profile>('/users/me/profile', { headers: sessionHeaders(), signal })
    .then(({ data }) => data)

export const saveProfile = (profile: ProfileFields, signal: AbortSignal) =>
  api
    .put<Profile>(
      '/users/me/profile',
      { ...profile, birthday: profile.birthday || null },
      { headers: sessionHeaders(), signal },
    )
    .then(({ data }) => data)

export const getActivity = (signal: AbortSignal) =>
  api
    .get<Activity>('/users/me/activity', { headers: sessionHeaders(), signal })
    .then(({ data }) => data)

export const listAdminProblems = (signal: AbortSignal) =>
  api
    .get<AdminProblem[]>('/admin/tasks', {
      headers: { ...sessionHeaders(), 'Cache-Control': 'no-cache' },
      signal,
    })
    .then(({ data }) => data)

export const createProblem = (body: NewProblem, signal: AbortSignal) =>
  api.post('/admin/tasks', body, { headers: sessionHeaders(), signal })

export const getAdminProblem = (id: string | number, signal: AbortSignal) =>
  api
    .get<AdminProblemDetail>(`/admin/tasks/${encodeURIComponent(id)}`, {
      headers: { ...sessionHeaders(), 'Cache-Control': 'no-cache' },
      signal,
    })
    .then(({ data }) => data)

export const updateProblem = (
  id: string | number,
  body: Omit<NewProblem, 'difficulty'> &
    Partial<Pick<NewProblem, 'difficulty'>>,
  signal: AbortSignal,
) =>
  api
    .put<{ difficulty?: number | null }>(
      `/admin/tasks/${encodeURIComponent(id)}`,
      body,
      { headers: sessionHeaders(), signal },
    )
    .then(({ data }) => data)

export const listProblems = (signal?: AbortSignal) =>
  api
    .get<Problem[]>('/tasks', {
      headers: { 'Cache-Control': 'no-cache' },
      signal,
    })
    .then(({ data }) => data)

export const getProblem = (id: string, signal: AbortSignal) =>
  api
    .get<ProblemDetail>(`/tasks/${encodeURIComponent(id)}`, {
      headers: sessionHeaders(),
      signal,
    })
    .then(({ data }) => data)

export const listSubmissions = (
  page: number,
  signal: AbortSignal,
  filters?: SubmissionFilters,
) =>
  api
    .get<SubmissionList>('/submissions', {
      headers: sessionHeaders(),
      params: { ...filters, page },
      signal,
    })
    .then(({ data }) => data)

export const sendSubmission = (
  task_id: number,
  source_code: string,
  signal: AbortSignal,
) =>
  api
    .post<Pick<Submission, 'record_id' | 'status'>>(
      '/submissions',
      { task_id, source_code },
      {
        headers: sessionHeaders(),
        signal,
      },
    )
    .then(({ data }) => data)

export const getSubmission = (id: string | number, signal: AbortSignal) =>
  api
    .get<SubmissionDetail>(`/submissions/${encodeURIComponent(id)}`, {
      headers: sessionHeaders(),
      signal,
    })
    .then(({ data }) => data)

export const statusLabels = {
  UPCOMING: '未开始',
  RUNNING: '进行中',
  ENDED: '已结束',
}
export type ContestStatus = keyof typeof statusLabels
interface ScoreRule {
  score_mode: 'ACM'
  penalty_minutes: number
  penalize_compile_error: boolean
}
interface ContestFields {
  score_rule: ScoreRule
  contest_name: string
  description: string
  start_time: string
  end_time: string
}
export interface Contest extends ContestFields {
  contest_id: number
  server_time: string
  status: ContestStatus
  registered: boolean
  participant_count: number
  task_count: number
}
export interface ContestDetail extends Contest {
  tasks: Omit<Problem, 'created_at'>[]
}
export interface ContestInput extends ContestFields {
  task_ids: number[]
}

export const listContests = (
  admin: boolean,
  params: {
    page: number
    keyword: string
    nearest?: boolean
    page_size?: number
    status?: ContestStatus
    registered?: boolean
  },
  signal: AbortSignal,
) =>
  api
    .get<{ items: Contest[]; total: number }>(
      admin ? '/admin/contests' : '/contests',
      { params, headers: sessionHeaders(), signal },
    )
    .then(({ data }) => data)

export const getContest = (id: number, signal: AbortSignal) =>
  api
    .get<ContestDetail>(`/contests/${id}`, {
      headers: sessionHeaders(),
      signal,
    })
    .then(({ data }) => data)

export const getAdminContest = (id: number, signal: AbortSignal) =>
  api
    .get<ContestInput & Contest>(`/admin/contests/${id}`, {
      headers: sessionHeaders(),
      signal,
    })
    .then(({ data }) => data)

export const saveContest = (
  id: number | undefined,
  body: ContestInput,
  signal: AbortSignal,
) =>
  api
    .request<{ contest_id: number }>({
      method: id ? 'PUT' : 'POST',
      url: id ? `/admin/contests/${id}` : '/admin/contests',
      data: body,
      headers: sessionHeaders(),
      signal,
    })
    .then(({ data }) => data)

export const registerContest = (id: number, signal: AbortSignal) =>
  api.post(
    `/contests/${id}/register`,
    {},
    { headers: sessionHeaders(), signal },
  )

export interface ContestTaskProgress extends Pick<
  Submission,
  'record_id' | 'status' | 'result'
> {
  submitted: number
  accepted: number
  judged: number
  pending: number
}

export interface ScoreCell {
  label: string
  accepted: boolean
  accepted_minutes: number | null
  wrong_count: number
  penalty: number
  first_blood: boolean
  pending: boolean
}
export interface Standing {
  user_id: number
  user_name: string
  display_name: string
  rank: number
  solved_count: number
  penalty: number
  task_results: ScoreCell[]
}
export interface PersonalScore extends Standing {
  task_count: number
  participant_count: number
  is_final: boolean
  progress: Record<number, ContestTaskProgress>
}
export interface Ranking extends ScoreRule {
  status: ContestStatus
  is_final: boolean
  pending_count: number
  participant_count: number
  tasks: { label: string; accepted_count: number; attempted_count: number }[]
  items: Standing[]
  total: number
  me: Standing | null
}
export interface MyContestSubmissions {
  items: (Pick<Submission, 'record_id' | 'result' | 'status' | 'created_at'> & {
    label: string
  })[]
  total: number
}
export const getPersonalScore = (id: number, signal: AbortSignal) =>
  api
    .get<PersonalScore>(`/contests/${id}/me`, {
      headers: sessionHeaders(),
      signal,
    })
    .then(({ data }) => data)
export const getRanking = (
  id: number,
  page: number,
  keyword: string,
  signal: AbortSignal,
) =>
  api
    .get<Ranking>(`/contests/${id}/ranking`, {
      headers: sessionHeaders(),
      params: { page, keyword },
      signal,
    })
    .then(({ data }) => data)
export const getContestSubmissions = (
  id: number,
  page: number,
  signal: AbortSignal,
) =>
  api
    .get<MyContestSubmissions>(`/contests/${id}/submissions`, {
      headers: sessionHeaders(),
      params: { page },
      signal,
    })
    .then(({ data }) => data)

interface DailyRow {
  rank: number
  user_id: number
  user_name: string
  solved: number
}

export const getDailyRanking = (signal: AbortSignal) =>
  api
    .get<{ items: DailyRow[]; me: DailyRow | null }>('/ranking/daily', {
      headers: sessionHeaders(),
      signal,
    })
    .then(({ data }) => data)

export const latestProblems = (signal: AbortSignal) =>
  api
    .get<(Problem & Pick<AdminProblem, 'accepted_count' | 'judged_count'>)[]>(
      '/tasks',
      {
        params: { latest: 6 },
        signal,
      },
    )
    .then(({ data }) => data)
