import { createRouter, createWebHistory } from 'vue-router'
import HomeView from '../views/HomeView.vue'
import NewAuditView from '../views/NewAuditView.vue'
import AuditView from '../views/AuditView.vue'
import ReportView from '../views/ReportView.vue'
import ConnectionsView from '../views/ConnectionsView.vue'
import LoginView from '../views/LoginView.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/login', component: LoginView, meta: { public: true } },
    { path: '/', component: HomeView },
    { path: '/new', component: NewAuditView },
    { path: '/audit/:id', component: AuditView },
    { path: '/report/:id', component: ReportView },
    { path: '/connections', component: ConnectionsView },
  ],
})

router.beforeEach((to) => {
  const token = localStorage.getItem('pg_token')
  if (!to.meta.public && !token) {
    return { path: '/login' }
  }
  if (to.path === '/login' && token) {
    return { path: '/' }
  }
})

export default router
