import { weekdayLabel } from "../../lib/weekdays";
import type { Routine } from "../../shared/routine";
import { ExerciseSummary } from "../ExerciseSummary";

// Bloque del servidor que repite en texto la rutina propuesta.
const PROPOSAL_PREFIX = "Rutina recomendada (todavía no está guardada):";

type MessageContentProps = {
  content: string;
  /** La rutina que propuso este mensaje, si propuso alguna. */
  routine?: Routine;
  pending: boolean;
};

/** La propuesta se muestra como lista; los avisos del mensaje se conservan. */
export function MessageContent({
  content,
  routine,
  pending,
}: MessageContentProps) {
  const blocks = content.split("\n\n");
  if (!routine || !blocks.some((block) => block.startsWith(PROPOSAL_PREFIX))) {
    return <p className="message__text">{content}</p>;
  }
  const { name, weekday, exercises } = routine;
  return blocks.map((block, index) =>
    block.startsWith(PROPOSAL_PREFIX) ? (
      <div key={index} className="proposal">
        <h2 className="proposal__name">{name}</h2>
        <p className="support">
          {weekdayLabel(weekday)}
          {pending ? ", todavía sin guardar" : ""}
        </p>
        <ul className="rows">
          {exercises.map((exercise) => (
            <li key={exercise.name} className="row">
              <ExerciseSummary exercise={exercise} />
            </li>
          ))}
        </ul>
      </div>
    ) : (
      <p key={index} className="message__text">
        {block}
      </p>
    ),
  );
}
