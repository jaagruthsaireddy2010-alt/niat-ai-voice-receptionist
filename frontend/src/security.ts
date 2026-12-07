// Activates automatically on deployed production builds (keeps localhost debuggable while you develop).
// Change `import.meta.env.PROD` to `true` only if you want to test the lock on localhost.
export function initClientSecurity() {
    if (!import.meta.env.PROD) return
  
    // 1. Block right-click context menu
    document.addEventListener('contextmenu', (e) => e.preventDefault())
  
    // 2. Block common DevTools & View Source keyboard shortcuts
    document.addEventListener('keydown', (e) => {
      const key = e.key.toUpperCase()
      const blocked =
        key === 'F12' ||
        (e.ctrlKey && e.shiftKey && ['I', 'J', 'C'].includes(key)) ||
        (e.ctrlKey && ['U', 'S'].includes(key)) ||
        (e.metaKey && e.altKey && ['I', 'J', 'C'].includes(key))
      if (blocked) {
        e.preventDefault()
        e.stopPropagation()
      }
    })
  
    // 3. Prevent dragging/copying UI assets outside inputs/textareas
    document.addEventListener('dragstart', (e) => e.preventDefault())
  }