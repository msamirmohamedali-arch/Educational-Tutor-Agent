export function QuestionOrigin({origin}) {
  const labels = {
    template_bank: "Question bank",
    course_retrieval: "Course-based fallback",
    external_service: "External generator"
  };

  return <span className="learning-tag">
    {labels[origin] || "Question"}
  </span>;
}

export function GradingFeedback({result}) {
  const labels = {
    local_rubric: "Local rubric grader",
    course_retrieval_overlap: "Course keyword-coverage grader",
    external_service: "External grader"
  };

  return <div className={`feedback-box ${result.is_correct?"":"feedback-review"}`}>
    <strong>
      Score: {result.score}/{result.max_score}
      {" - "}
      {result.is_correct?"Passed":"Needs review"}
    </strong>

    <p>{result.feedback}</p>

    <span className="learning-tag">
      {labels[result.graded_by] || "Grader not specified"}
    </span>

    {result.criteria_results?.length>0 &&
      <div className="rubric-details">
        <h4>Rubric breakdown</h4>

        {result.criteria_results.map((c,i)=>
          <div className="rubric-row" key={i}>
            <strong>{c.points_awarded}/{c.max_points}</strong>
            <span>{c.comment || c.id}</span>
          </div>
        )}
      </div>
    }

    {result.misconception_tags?.length>0 &&
      <div className="rubric-details">
        <h4>Misconceptions</h4>
        {result.misconception_tags.map(tag=>
          <span className="learning-tag" key={tag}>
            {tag.replaceAll("_"," ")}
          </span>
        )}
      </div>
    }

    {result.graded_by==="course_retrieval_overlap" &&
      <p>
        This is a keyword-based assessment and may miss
        correct answers expressed in different words.
      </p>
    }
  </div>;
}

export function NextActivity({
  data, error, topics, onOpen, onRetry, disabled
}) {
  const activity = data?.activity;

  const topicName = topics.find(t=>t.id===activity?.topic)?.name
    || activity?.topic?.replaceAll("_"," ");

  return <div className="panel next-activity-panel">
    <div className="panel-heading">
      <h3>Recommended next activity</h3>
      <button className="secondary-button" onClick={onRetry}>
        Refresh
      </button>
    </div>

    {error && <p className="api-error" role="alert">{error}</p>}

    {!activity && !error && <p>Loading recommendation...</p>}

    {activity && <>

      <h3>{topicName}</h3>

      <div className="learning-tags">
        <span className="learning-tag">{activity.type}</span>
        <span className="learning-tag">{activity.difficulty}</span>
      </div>

      <p>{data.reason}</p>

      <button className="primary-button"
        disabled={disabled}
        onClick={()=>onOpen(activity)}>
        {activity.type==="explain"?"Ask the tutor":
          activity.type==="review"?"Start review":"Start practice"}
      </button>
    </>}
  </div>;
}
