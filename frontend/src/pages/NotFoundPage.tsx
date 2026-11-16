import { Compass } from 'lucide-react'
import { Link } from 'react-router-dom'

import { EmptyState } from '../components/ui/Feedback'
import { PageHeader } from '../components/ui/PageHeader'

export default function NotFoundPage() {
  return (
    <div className="space-y-6">
      <PageHeader eyebrow="404" title="Page not found" />
      <EmptyState
        title="This page does not exist"
        description="The address may be mistyped, or the page moved. Use the navigation to reach the dashboard, the prediction form or the model card."
        icon={<Compass className="size-5" aria-hidden="true" />}
        action={
          <Link to="/" className="btn-primary mt-1">
            Back to overview
          </Link>
        }
      />
    </div>
  )
}
