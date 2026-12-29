<template>
  <nav class="management-nav" aria-label="管理后台">
    <RouterLink :to="{ name: 'admin' }">题目管理</RouterLink>
    <RouterLink :to="{ name: 'admin-contests' }">比赛管理</RouterLink>
  </nav>
</template>

<style scoped>
.management-nav {
  display: flex;
  flex-wrap: wrap;
  gap: 18px;
}
.management-nav a {
  padding: 8px 0;
  border-bottom: 2px solid transparent;
  color: var(--muted);
  font-weight: 600;
}
.management-nav a:hover,
.management-nav .router-link-exact-active {
  color: #242424;
}
.management-nav .router-link-exact-active {
  border-bottom-color: var(--action);
}
</style>
