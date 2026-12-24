import { useEffect, useRef, type ReactNode } from 'react'

interface Props {
  title: string
  onClose: () => void
  children: ReactNode
}

export function Dialog({ title, onClose, children }: Props) {
  const ref = useRef<HTMLDialogElement>(null)

  useEffect(() => {
    const dialog = ref.current
    dialog?.showModal()
    return () => dialog?.close()
  }, [])

  return (
    <dialog
      ref={ref}
      aria-label={title}
      className="m-auto max-h-[90dvh] w-[min(440px,calc(100%-28px))] overflow-auto rounded-[28px] bg-card p-5.5 text-ink backdrop:bg-ink/50"
      // Escape cierra sin guardar
      onCancel={(event) => {
        event.preventDefault()
        onClose()
      }}
    >
      <h2 className="display-type mb-3.5 text-[20px] font-extrabold">{title}</h2>
      {children}
    </dialog>
  )
}
