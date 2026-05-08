<script setup>
import { computed, ref } from "vue";

const apiBaseUrl = ref("http://127.0.0.1:8000");
const authBaseUrl = ref("http://127.0.0.1:3001");
const userId = ref("u001");
const token = ref("");
const file = ref(null);
const uploadResult = ref(null);
const countResult = ref(null);
const previewResult = ref(null);
const loginLoading = ref(false);
const uploadLoading = ref(false);
const countLoading = ref(false);
const previewLoading = ref(false);
const showPreview = ref(false);
const wsConnected = ref(false);
const wsSessionId = ref("session-001");
const chatInput = ref("");
const chatMessages = ref([]);
let ws = null;

const wsUrl = computed(() => {
  const base = apiBaseUrl.value.replace("http://", "ws://").replace("https://", "wss://");
  return `${base}/api/v1/rag/chat?sessionId=${encodeURIComponent(wsSessionId.value)}&token=${encodeURIComponent(token.value)}`;
});

async function loginAndGetToken() {
  loginLoading.value = true;
  try {
    const response = await fetch(`${authBaseUrl.value}/login`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ userId: userId.value }),
    });
    const data = await response.json();
    if (!response.ok) {
      throw new Error(data.message || "登录失败");
    }
    token.value = data.data.token;
  } catch (error) {
    alert(error.message || "登录失败");
  } finally {
    loginLoading.value = false;
  }
}

async function previewFile() {
  if (!file.value) {
    alert("请先选择文件");
    return;
  }
  if (!token.value) {
    alert("请先获取 token");
    return;
  }

  previewLoading.value = true;
  previewResult.value = null;
  showPreview.value = false;
  try {
    const formData = new FormData();
    formData.append("file", file.value);
    const response = await fetch(`${apiBaseUrl.value}/api/v1/rag/preview`, {
      method: "POST",
      headers: { Authorization: `Bearer ${token.value}` },
      body: formData,
    });
    const data = await response.json();
    if (!response.ok) {
      throw new Error(data.detail || data.message || "预览失败");
    }
    previewResult.value = data;
    showPreview.value = true;
  } catch (error) {
    alert(error.message || "预览失败");
  } finally {
    previewLoading.value = false;
  }
}

async function uploadFile() {
  if (!file.value) {
    alert("请先选择文件");
    return;
  }
  if (!token.value) {
    alert("请先获取 token");
    return;
  }

  uploadLoading.value = true;
  uploadResult.value = null;
  try {
    const formData = new FormData();
    formData.append("file", file.value);
    const response = await fetch(`${apiBaseUrl.value}/api/v1/rag/import`, {
      method: "POST",
      headers: { Authorization: `Bearer ${token.value}` },
      body: formData,
    });
    const data = await response.json();
    if (!response.ok) {
      throw new Error(data.detail || data.message || "上传失败");
    }
    uploadResult.value = data;
    showPreview.value = false; // 导入成功后关闭预览
  } catch (error) {
    alert(error.message || "上传失败");
  } finally {
    uploadLoading.value = false;
  }
}

async function fetchCount() {
  if (!token.value) {
    alert("请先获取 token");
    return;
  }
  countLoading.value = true;
  countResult.value = null;
  try {
    const response = await fetch(`${apiBaseUrl.value}/api/v1/rag/count`, {
      headers: { Authorization: `Bearer ${token.value}` },
    });
    const data = await response.json();
    if (!response.ok) {
      throw new Error(data.detail || data.message || "查询失败");
    }
    countResult.value = data;
  } catch (error) {
    alert(error.message || "查询失败");
  } finally {
    countLoading.value = false;
  }
}

function connectWs() {
  if (!token.value) {
    alert("请先获取 token");
    return;
  }
  if (ws) {
    ws.close();
  }

  ws = new WebSocket(wsUrl.value);
  ws.onopen = () => {
    wsConnected.value = true;
  };
  ws.onclose = () => {
    wsConnected.value = false;
  };
  ws.onerror = () => {
    wsConnected.value = false;
  };
  ws.onmessage = (event) => {
    const data = JSON.parse(event.data);
    if (data.type === "connected") {
      chatMessages.value.push(`[system] ws connected: ${data.sessionId}`);
      return;
    }
    if (data.type === "retrieval") {
      chatMessages.value.push(`[retrieval] ${JSON.stringify(data.items)}`);
      return;
    }
    if (data.type === "token") {
      const last = chatMessages.value[chatMessages.value.length - 1];
      if (!last || !last.startsWith("[assistant]")) {
        chatMessages.value.push(`[assistant] ${data.content}`);
      } else {
        chatMessages.value[chatMessages.value.length - 1] = `${last}${data.content}`;
      }
      return;
    }
    if (data.type === "done") {
      chatMessages.value.push("[system] done");
      return;
    }
    if (data.type === "error") {
      chatMessages.value.push(`[error] ${data.message}`);
    }
  };
}

function disconnectWs() {
  if (ws) {
    ws.close();
    ws = null;
  }
  wsConnected.value = false;
}

function sendChat() {
  if (!ws || ws.readyState !== WebSocket.OPEN) {
    alert("请先连接 WebSocket");
    return;
  }
  const message = chatInput.value.trim();
  if (!message) {
    return;
  }
  chatMessages.value.push(`[user] ${message}`);
  ws.send(JSON.stringify({ type: "user_message", message }));
  chatInput.value = "";
}
</script>

<template>
  <main class="page">
    <h1>RAG 可视化面板</h1>

    <section class="card">
      <h2>服务配置</h2>
      <div class="row">
        <label>API 服务地址</label>
        <input v-model="apiBaseUrl" />
      </div>
      <div class="row">
        <label>Mock Auth 地址</label>
        <input v-model="authBaseUrl" />
      </div>
      <div class="row">
        <label>用户唯一标识</label>
        <input v-model="userId" />
      </div>
      <button :disabled="loginLoading" @click="loginAndGetToken">
        {{ loginLoading ? "登录中..." : "模拟登录并获取 Token" }}
      </button>
      <textarea readonly :value="token" placeholder="登录后展示 token"></textarea>
    </section>

    <section class="card">
      <h2>文件上传导入</h2>
      <input type="file" accept=".csv,.docx,.pdf" @change="(e) => (file = e.target.files?.[0] || null)" />
      <div class="actions">
        <button :disabled="previewLoading" @click="previewFile">
          {{ previewLoading ? "预览中..." : "预览分块" }}
        </button>
        <button :disabled="uploadLoading || !showPreview" @click="uploadFile">
          {{ uploadLoading ? "导入中..." : "确认导入" }}
        </button>
        <button :disabled="countLoading" @click="fetchCount">
          {{ countLoading ? "查询中..." : "查询当前用户文档数" }}
        </button>
      </div>
      
      <!-- 预览区域 -->
      <div v-if="showPreview && previewResult" class="preview-section">
        <h3>文件分块预览</h3>
        <p>文件: {{ previewResult.data.source }}</p>
        <p>总块数: {{ previewResult.data.totalChunks }}</p>
        
        <div class="chunks-preview">
          <div v-for="(chunk, index) in previewResult.data.chunks" :key="chunk.id" class="chunk-item">
            <div class="chunk-header">
              <span class="chunk-index">块 {{ index + 1 }}</span>
              <span class="chunk-title" v-if="chunk.title">{{ chunk.title }}</span>
              <span class="chunk-length">{{ chunk.text_length }} 字符</span>
            </div>
            <div class="chunk-preview">{{ chunk.text_preview }}</div>
            <div class="chunk-meta">
              <span>段落数: {{ chunk.paragraph_count }}</span>
              <span v-if="chunk.level !== null">级别: {{ chunk.level }}</span>
            </div>
          </div>
        </div>
      </div>
      
      <pre v-if="uploadResult">{{ JSON.stringify(uploadResult, null, 2) }}</pre>
      <pre v-if="countResult">{{ JSON.stringify(countResult, null, 2) }}</pre>
    </section>

    <section class="card">
      <h2>聊天 WebSocket</h2>
      <div class="row">
        <label>SessionId</label>
        <input v-model="wsSessionId" />
      </div>
      <div class="actions">
        <button @click="connectWs">连接 WS</button>
        <button @click="disconnectWs">断开 WS</button>
        <span>{{ wsConnected ? "已连接" : "未连接" }}</span>
      </div>
      <div class="chat">
        <div v-for="(msg, idx) in chatMessages" :key="idx" class="msg">{{ msg }}</div>
      </div>
      <div class="actions">
        <input v-model="chatInput" placeholder="输入问题，例如：中电软件园在哪里？" @keyup.enter="sendChat" />
        <button @click="sendChat">发送</button>
      </div>
    </section>
  </main>
</template>

<style scoped>
.preview-section {
  margin-top: 20px;
  padding: 15px;
  background-color: #f8f9fa;
  border-radius: 8px;
  border: 1px solid #dee2e6;
}

.preview-section h3 {
  margin-top: 0;
  color: #495057;
}

.chunks-preview {
  max-height: 400px;
  overflow-y: auto;
  margin-top: 15px;
}

.chunk-item {
  background-color: white;
  border: 1px solid #dee2e6;
  border-radius: 6px;
  padding: 12px;
  margin-bottom: 10px;
}

.chunk-header {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 8px;
}

.chunk-index {
  background-color: #007bff;
  color: white;
  padding: 2px 8px;
  border-radius: 4px;
  font-size: 12px;
}

.chunk-title {
  font-weight: bold;
  color: #495057;
}

.chunk-length {
  color: #6c757d;
  font-size: 12px;
  margin-left: auto;
}

.chunk-preview {
  color: #6c757d;
  font-size: 14px;
  line-height: 1.5;
  margin-bottom: 8px;
}

.chunk-meta {
  display: flex;
  gap: 15px;
  font-size: 12px;
  color: #6c757d;
}

.actions {
  display: flex;
  gap: 10px;
  margin-top: 15px;
}

button:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}
</style>
