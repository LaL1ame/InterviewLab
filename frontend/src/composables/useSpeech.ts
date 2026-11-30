import { onBeforeUnmount, ref } from 'vue'

const ERROR_MESSAGES: Record<string, string> = {
  'not-allowed': '麦克风权限被拒绝,请在浏览器地址栏允许麦克风访问。',
  'service-not-allowed': '当前页面无法使用语音识别服务,请检查浏览器设置。',
  'audio-capture': '未检测到麦克风设备。',
  network: '语音识别网络异常,请稍后重试。',
  'no-speech': '没有识别到语音,请重新开始说话。',
  aborted: '语音识别已取消。',
}

export function useSpeechRecognition() {
  const supported =
    typeof window !== 'undefined' &&
    Boolean(window.SpeechRecognition || window.webkitSpeechRecognition)
  const listening = ref(false)
  const error = ref('')
  let recognition: SpeechRecognitionLike | null = null

  function start(currentText: string, onTranscript: (text: string) => void): void {
    error.value = ''
    if (!supported) {
      error.value = '当前浏览器不支持语音识别,请使用 Chrome 或 Edge。'
      return
    }
    if (listening.value) return
    const Ctor = window.SpeechRecognition || window.webkitSpeechRecognition
    if (!Ctor) return
    const instance = new Ctor()
    instance.lang = 'zh-CN'
    instance.continuous = true
    instance.interimResults = true
    const baseText = currentText.trim() ? `${currentText.trim().replace(/\s+$/, '')} ` : ''
    let finalText = ''
    instance.onstart = () => {
      listening.value = true
    }
    instance.onresult = (event) => {
      let interim = ''
      for (let index = event.resultIndex; index < event.results.length; index += 1) {
        const result = event.results[index]
        if (result.isFinal) finalText += result[0].transcript
        else interim += result[0].transcript
      }
      onTranscript(`${baseText}${finalText}${interim}`)
    }
    instance.onerror = (event) => {
      error.value = ERROR_MESSAGES[event.error] ?? `语音识别出错:${event.error}`
    }
    instance.onend = () => {
      listening.value = false
    }
    recognition = instance
    try {
      instance.start()
    } catch {
      error.value = '无法启动语音识别,请稍后重试或直接输入文字。'
      listening.value = false
    }
  }

  function stop(): void {
    recognition?.stop()
  }

  function dispose(): void {
    recognition?.abort()
    recognition = null
    listening.value = false
  }

  onBeforeUnmount(dispose)

  return { supported, listening, error, start, stop, dispose }
}

function stripMarkdown(text: string): string {
  return text
    .replace(/```[\s\S]*?```/g, ' 代码块 ')
    .replace(/[#*_>`~]/g, '')
    .replace(/\[(.*?)\]\(.*?\)/g, '$1')
    .trim()
}

export function useSpeechSynthesis() {
  const supported = typeof window !== 'undefined' && 'speechSynthesis' in window
  const speaking = ref(false)
  let voice: SpeechSynthesisVoice | null = null

  function pickVoice(): void {
    if (!supported) return
    const voices = window.speechSynthesis.getVoices()
    voice =
      voices.find(
        (item) =>
          /^zh/i.test(item.lang) &&
          /Xiaoxiao|Huihui|Yaoyao|Tingting|Kangkang|Mandarin|中文|Chinese/i.test(item.name),
      ) ??
      voices.find((item) => /^zh/i.test(item.lang)) ??
      null
  }

  if (supported) {
    pickVoice()
    window.speechSynthesis.addEventListener('voiceschanged', pickVoice)
  }

  function cancel(): void {
    if (!supported) return
    window.speechSynthesis.cancel()
    speaking.value = false
  }

  function speak(text: string, rate = 1): void {
    if (!supported || !text.trim()) return
    cancel()
    const utterance = new SpeechSynthesisUtterance(stripMarkdown(text))
    utterance.lang = 'zh-CN'
    utterance.rate = Math.min(2, Math.max(0.5, rate))
    if (voice) utterance.voice = voice
    utterance.onstart = () => {
      speaking.value = true
    }
    utterance.onend = () => {
      speaking.value = false
    }
    utterance.onerror = () => {
      speaking.value = false
    }
    window.speechSynthesis.speak(utterance)
  }

  onBeforeUnmount(() => {
    cancel()
    if (supported) window.speechSynthesis.removeEventListener('voiceschanged', pickVoice)
  })

  return { supported, speaking, speak, cancel }
}
