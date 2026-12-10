"use client";

import { MessageCircle } from "lucide-react";
import type {
  BookPayload,
  ChapterContent,
  IllustrationAsset,
} from "@/lib/types";
import { resolveAssetUrl } from "@/lib/api";
import { EditableParagraph } from "./EditableParagraph";
import { RedrawableImage } from "./RedrawImageButton";

export type PictureBookLayoutProps = {
  jobId: string;
  payload: BookPayload;
  vocabHighlight: boolean;
  onSaveParagraph: (
    chapterIndex: number,
    paragraphIndex: number,
    text: string,
  ) => Promise<void>;
  onRedraw: (args: {
    asset_id?: string;
    page_number: number;
    prompt_override?: string;
  }) => Promise<void>;
};

function illustrationForChapter(
  illustrations: IllustrationAsset[],
  chapter: ChapterContent,
): IllustrationAsset | undefined {
  return (
    illustrations.find((i) => i.chapter_index === chapter.chapter_index) ??
    illustrations.find((i) => i.page_number === chapter.chapter_index)
  );
}

/**
 * Mode A — large illustration (~70–80%), short serif text, parent-prompt footer.
 */
export function PictureBookLayout({
  jobId,
  payload,
  vocabHighlight,
  onSaveParagraph,
  onRedraw,
}: PictureBookLayoutProps) {
  const title = payload.outline?.book_title ?? "Picture Book";

  return (
    <div className="space-y-10">
      <header className="animate-fade-up text-center">
        <p className="text-xs font-semibold uppercase tracking-[0.18em] text-moss">
          Picture Book · Full Bleed
        </p>
        <h1 className="mt-2 font-display text-3xl text-ink sm:text-4xl">
          {title}
        </h1>
        {payload.outline?.subtitle ? (
          <p className="mt-2 text-sm text-ink-muted">{payload.outline.subtitle}</p>
        ) : null}
      </header>

      {payload.chapters.map((chapter, idx) => {
        const asset = illustrationForChapter(payload.illustrations, chapter);
        const imageSrc = asset
          ? resolveAssetUrl(
              asset.image_local_path,
              jobId,
              `page-${chapter.chapter_index}.png`,
            )
          : null;

        return (
          <article
            key={chapter.chapter_index}
            className="surface-card animate-fade-up overflow-hidden"
            style={{ animationDelay: `${idx * 60}ms` }}
          >
            <div className="grid min-h-[440px] lg:grid-cols-[1.55fr_1fr]">
              <RedrawableImage
                jobId={jobId}
                asset={asset}
                pageNumber={asset?.page_number ?? chapter.chapter_index}
                imageSrc={imageSrc}
                alt={`${chapter.title} illustration`}
                className="min-h-[280px] bg-moss-mist/60 lg:min-h-full"
                imageClassName="min-h-[280px] lg:min-h-full"
                onRedraw={onRedraw}
              />

              <div className="flex flex-col justify-between gap-6 p-6 sm:p-8">
                <div>
                  <p className="text-[11px] font-semibold uppercase tracking-wider text-moss">
                    Spread {chapter.chapter_index}
                  </p>
                  <h2 className="mt-1 font-display text-xl text-ink sm:text-2xl">
                    {chapter.title}
                  </h2>
                  <div className="mt-5 space-y-4">
                    {chapter.paragraphs.map((para, pi) => (
                      <EditableParagraph
                        key={`${chapter.chapter_index}-${pi}`}
                        text={para}
                        annotations={chapter.annotations}
                        vocabHighlight={vocabHighlight}
                        className="font-display text-lg leading-relaxed text-ink sm:text-xl sm:leading-relaxed"
                        onSave={(next) =>
                          onSaveParagraph(chapter.chapter_index, pi, next)
                        }
                      />
                    ))}
                  </div>
                </div>

                {chapter.parent_prompt ? (
                  <div className="flex items-start gap-2.5 rounded-xl bg-paper p-4 text-sm text-ink-muted ring-1 ring-paper-line">
                    <MessageCircle className="mt-0.5 h-4 w-4 shrink-0 text-moss" />
                    <div>
                      <p className="text-[11px] font-semibold uppercase tracking-wide text-moss">
                        亲子互动
                      </p>
                      <p className="mt-1 leading-relaxed">{chapter.parent_prompt}</p>
                    </div>
                  </div>
                ) : null}
              </div>
            </div>
          </article>
        );
      })}
    </div>
  );
}
