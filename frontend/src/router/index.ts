import { createRouter, createWebHistory } from 'vue-router'
import DashboardView from '@/views/DashboardView.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', redirect: '/dashboard' },
    {
      path: '/dashboard',
      name: 'dashboard',
      component: DashboardView,
      meta: { title: '工作台' },
    },
    {
      path: '/interviews/new',
      name: 'interview-create',
      component: () => import('@/views/CreateInterviewView.vue'),
      meta: { title: '创建面试' },
    },
    {
      path: '/interviews/:id(\\d+)',
      name: 'interview',
      component: () => import('@/views/InterviewView.vue'),
      meta: { title: '面试工作台' },
    },
    {
      path: '/interviews/:id(\\d+)/report',
      name: 'report',
      component: () => import('@/views/ReportView.vue'),
      meta: { title: '面试报告' },
    },
    {
      path: '/history',
      name: 'history',
      component: () => import('@/views/HistoryView.vue'),
      meta: { title: '历史记录' },
    },
    {
      path: '/settings',
      name: 'settings',
      component: () => import('@/views/SettingsView.vue'),
      meta: { title: '设置' },
    },
    { path: '/:pathMatch(.*)*', redirect: '/dashboard' },
  ],
  scrollBehavior: () => ({ top: 0 }),
})

router.afterEach((to) => {
  const title = typeof to.meta.title === 'string' ? to.meta.title : ''
  document.title = title ? `${title} · InterviewLab` : 'InterviewLab'
})

export default router
