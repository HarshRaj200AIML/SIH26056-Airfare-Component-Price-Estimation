import { MessageCircleQuestion, Send, Sparkles } from 'lucide-react'
import { useState } from 'react'

import type {
  ExplanationAnswerResponse,
  ExplanationRequestInput,
} from '../../lib/api/types'
import { api } from '../../lib/api/endpoints'
import { Alert } from '../ui/Alert'
import { Badge } from '../ui/Badge'
import { Button } from '../ui/Button'

const SUGGESTED_QUESTIONS = [
  'Why this price?',
  'What increased my fare?',
  'What decreased my fare?',
  'Is this a guaranteed fare?',
]

const TOP_K = 10

/**
 * Grounded question-and-answer panel.
 *
 * The answer is produced by the backend from the same SHAP explanation this page displays. The
 * browser never invents an answer, never sends the question to a third-party AI service and never
 * treats an unsupported question as if it had one.
 */
export function ExplanationAssistant({ request }: { request: ExplanationRequestInput }) {
  const [question, setQuestion] = useState('')
  const [asked, setAsked] = useState<string | null>(null)
  const [answer, setAnswer] = useState<ExplanationAnswerResponse | null>(null)
  const [error, setError] = useState<unknown>(null)
  const [loading, setLoading] = useState(false)

  async function ask(text: string) {
    const value = text.trim()
    if (!value || loading) return
    setLoading(true)
    setError(null)
    setAsked(value)
    try {
      const response = await api.askExplanation({
        ...request,
        question: value,
        top_k: TOP_K,
      })
      setAnswer(response)
    } catch (err) {
      setAnswer(null)
      setError(err)
    } finally {
      setLoading(false)
    }
  }

  return (
    <section aria-labelledby="explanation-assistant-heading" className="space-y-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2
            id="explanation-assistant-heading"
            className="flex items-center gap-2 text-sm font-semibold text-ink-900"
          >
            <Sparkles className="size-4 text-brand-600" aria-hidden="true" />
            Explanation assistant
          </h2>
          <p className="mt-1 max-w-2xl text-[13px] leading-relaxed text-ink-500">
            Answers are generated deterministically from this prediction&apos;s computed explanation.
            No external AI service is called and your inputs are not sent anywhere else.
          </p>
        </div>
        <Badge tone="neutral">grounded Q&amp;A</Badge>
      </div>

      <div className="flex flex-wrap gap-2" aria-label="Suggested questions">
        {SUGGESTED_QUESTIONS.map((suggestion) => (
          <button
            key={suggestion}
            type="button"
            className="rounded-full border border-line bg-surface px-3 py-1.5 text-[12px] font-medium text-ink-700 transition hover:border-brand-300 hover:text-brand-700 disabled:cursor-not-allowed disabled:opacity-60"
            onClick={() => {
              setQuestion(suggestion)
              void ask(suggestion)
            }}
            disabled={loading}
          >
            {suggestion}
          </button>
        ))}
      </div>

      <form
        className="flex flex-col gap-2 sm:flex-row sm:items-end"
        onSubmit={(event) => {
          event.preventDefault()
          void ask(question)
        }}
      >
        <div className="min-w-0 flex-1">
          <label htmlFor="explanation-question" className="mb-1.5 block text-[12px] font-medium text-ink-700">
            Ask about this estimate
          </label>
          <input
            id="explanation-question"
            name="question"
            type="text"
            value={question}
            onChange={(event) => setQuestion(event.target.value)}
            maxLength={400}
            placeholder="e.g. Which feature influenced the prediction most?"
            className="w-full rounded-lg border border-line bg-surface px-3.5 py-2.5 text-sm text-ink-900 outline-none transition placeholder:text-ink-400 focus:border-brand-400 focus:ring-2 focus:ring-brand-100"
            disabled={loading}
            aria-describedby="explanation-question-note"
          />
          <p id="explanation-question-note" className="mt-1 text-[11px] text-ink-400">
            Answered only from the explanation shown on this page; unsupported questions are refused.
          </p>
        </div>
        <Button
          type="submit"
          variant="secondary"
          loading={loading}
          disabled={!question.trim()}
          icon={<Send className="size-4" aria-hidden="true" />}
        >
          Ask
        </Button>
      </form>

      <div aria-live="polite" aria-busy={loading || undefined}>
        {loading ? (
          <div className="flex items-center gap-2 rounded-xl border border-line bg-canvas px-4 py-3 text-[13px] text-ink-500">
            <MessageCircleQuestion className="size-4 animate-pulse text-brand-600" aria-hidden="true" />
            Checking the computed explanation…
          </div>
        ) : null}

        {error ? (
          <Alert tone="danger" title="The explanation assistant could not answer" live>
            {error instanceof Error ? error.message : 'Please retry the question.'}
          </Alert>
        ) : null}

        {answer && !loading ? (
          <div className="rounded-xl border border-line bg-canvas p-4">
            <div className="flex flex-wrap items-center gap-2">
              <Badge tone={answer.grounded ? 'brand' : 'neutral'}>
                {answer.grounded ? 'Grounded in this explanation' : 'Not answerable from this explanation'}
              </Badge>
              <span className="text-[11px] text-ink-400">intent: {answer.intent}</span>
            </div>
            {asked ? (
              <p className="mt-3 text-[11px] font-medium tracking-wide text-ink-400 uppercase">
                You asked
              </p>
            ) : null}
            {asked ? <p className="text-[13px] font-medium text-ink-700">{asked}</p> : null}
            <p className="mt-2 text-sm leading-relaxed text-ink-900 [overflow-wrap:anywhere]">
              {answer.answer}
            </p>
            <details className="mt-3 text-[12px] text-ink-500">
              <summary className="cursor-pointer font-medium text-ink-700">
                Facts used for this answer
              </summary>
              {answer.facts_used.length > 0 ? (
                <ul className="mt-2 list-disc space-y-1 pl-5">
                  {answer.facts_used.map((fact) => (
                    <li key={fact} className="font-mono text-[11px]">
                      {fact}
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="mt-2">No explanation facts were cited for this answer.</p>
              )}
            </details>
            <details className="mt-2 text-[12px] text-ink-500">
              <summary className="cursor-pointer font-medium text-ink-700">Limitations</summary>
              <ul className="mt-2 list-disc space-y-1 pl-5">
                {answer.limitations.map((limitation) => (
                  <li key={limitation}>{limitation}</li>
                ))}
              </ul>
            </details>
          </div>
        ) : null}

        {!answer && !loading && !error ? (
          <p className="text-[13px] text-ink-500">
            Choose a suggested question or type your own. Answers never claim a cause the model did
            not measure.
          </p>
        ) : null}
      </div>
    </section>
  )
}
