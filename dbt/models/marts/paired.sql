SELECT b.model baseline, count(*) games,
       count_if(cast(e.hit as boolean) AND NOT cast(b.hit as boolean)) elo_only, count_if(cast(b.hit as boolean) AND NOT cast(e.hit as boolean)) baseline_only,
       count_if(cast(e.hit as boolean) AND cast(b.hit as boolean)) both_correct, count_if(NOT cast(e.hit as boolean) AND NOT cast(b.hit as boolean)) both_wrong,
       avg(b.loss-e.loss) loss_reduction
FROM {{ ref('predictions') }} e JOIN {{ ref('predictions') }} b USING(line)
WHERE e.model='Elo' AND b.model<>'Elo' GROUP BY b.model
