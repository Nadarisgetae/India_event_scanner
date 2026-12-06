import { BookOpen, AlertCircle, Building2, Clock, Lightbulb, CheckCircle } from 'lucide-react';
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from './Card';
import type { CaseStudyStory } from '@/types';

interface CaseStudyStoryCardProps {
  story: CaseStudyStory;
}

export function CaseStudyStoryCard({ story }: CaseStudyStoryCardProps) {
  return (
    <Card
      variant="default"
      padding="lg"
      id="case-study-story"
      className="border-brand/30 bg-surface"
    >
      <CardHeader>
        <CardTitle className="flex items-center gap-2 text-lg">
          <BookOpen className="h-5 w-5 text-brand" />
          {story.title || 'Complete Story & Case-Study Summary'}
        </CardTitle>
        <CardDescription>
          Everything in this report explained simply—like a short case study with zero finance jargon
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4 text-sm leading-relaxed">
        <div className="p-4 rounded-lg bg-surface-2 border border-border">
          <p className="font-semibold text-text flex items-center gap-2 mb-1">
            <AlertCircle className="h-4 w-4 text-brand flex-shrink-0" />
            1. What the Problem Is
          </p>
          <p className="text-text-muted">{story.the_problem}</p>
        </div>

        <div className="p-4 rounded-lg bg-surface-2 border border-border">
          <p className="font-semibold text-text flex items-center gap-2 mb-1">
            <Building2 className="h-4 w-4 text-brand flex-shrink-0" />
            2. Who Gets Hurt or Helped Most
          </p>
          <p className="text-text-muted">{story.who_gets_hit_or_helped}</p>
        </div>

        <div className="p-4 rounded-lg bg-surface-2 border border-border">
          <p className="font-semibold text-text flex items-center gap-2 mb-1">
            <Clock className="h-4 w-4 text-brand flex-shrink-0" />
            3. What Will Happen Next (The Full Analysis)
          </p>
          <p className="text-text-muted">{story.what_will_happen_next}</p>
        </div>

        <div className="p-4 rounded-lg bg-brand-light/30 border border-brand/20">
          <p className="font-semibold text-brand flex items-center gap-2 mb-1">
            <Lightbulb className="h-4 w-4 flex-shrink-0" />
            4. Real-Life Mini Case Study
          </p>
          <p className="text-text">{story.everyday_example}</p>
        </div>

        <div className="p-4 rounded-lg bg-bucket-positive-bg/30 border border-bucket-positive-border">
          <p className="font-semibold text-text flex items-center gap-2 mb-2">
            <CheckCircle className="h-4 w-4 text-bucket-positive flex-shrink-0" />
            5. What You Should Do &amp; Watch Next
          </p>
          <ul className="list-disc list-inside space-y-1.5 text-text-muted">
            {(story.what_you_should_do ?? []).map((step, idx) => (
              <li key={idx}>{step}</li>
            ))}
          </ul>
        </div>
      </CardContent>
    </Card>
  );
}
