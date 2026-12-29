import { createRouter, createWebHistory, START_LOCATION } from 'vue-router'
import { useAuthStore } from '../stores/auth'

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    { path: '/', redirect: '/problems' },
    {
      path: '/profile',
      name: 'profile',
      meta: { requiresAuth: true },
      component: () => import('../views/profile/ProfilePage.vue'),
    },
    {
      path: '/profile/edit',
      name: 'profile-edit',
      meta: { requiresAuth: true },
      component: () => import('../views/profile/EditProfilePage.vue'),
    },
    {
      path: '/problems',
      name: 'problems',
      component: () => import('../views/problems/ProblemListPage.vue'),
    },
    {
      path: '/problems/:id',
      name: 'problem',
      component: () => import('../views/problems/ProblemPage.vue'),
    },
    {
      path: '/submissions',
      name: 'submissions',
      meta: { requiresAuth: true },
      component: () => import('../views/submissions/SubmissionListPage.vue'),
    },
    {
      path: '/submissions/:id',
      name: 'submission',
      meta: { requiresAuth: true },
      component: () => import('../views/submissions/SubmissionPage.vue'),
    },
    {
      path: '/admin',
      name: 'admin',
      meta: { requiresAuth: true, requiresAdmin: true },
      component: () => import('../views/AdminPage.vue'),
    },
    {
      path: '/admin/tasks/new',
      name: 'admin-create',
      meta: { requiresAuth: true, requiresAdmin: true },
      component: () => import('../views/AdminCreateProblemPage.vue'),
    },
    {
      path: '/admin/tasks/:id/edit',
      name: 'admin-edit',
      meta: { requiresAuth: true, requiresAdmin: true },
      component: () => import('../views/AdminCreateProblemPage.vue'),
    },
    { path: '/:pathMatch(.*)*', redirect: '/problems' },
  ],
})

router.beforeEach((to, from) => {
  const auth = useAuthStore()
  if (to.meta.requiresAuth && !auth.token) {
    auth.open('login', to.fullPath)
    return from === START_LOCATION ? { name: 'problems', replace: true } : false
  }
})

export default router
