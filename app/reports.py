"""Read-only progress report; retakes replace earlier results within one assessment."""


def progress_report(db, group_id=None, semester=None):
    sql = """
    WITH latest AS (
      SELECT g.* FROM grades g
      WHERE NOT EXISTS (
        SELECT 1 FROM grades newer
        WHERE newer.enrollment_id=g.enrollment_id AND newer.assessment=g.assessment
          AND newer.attempt>g.attempt
      )
    )
    SELECT e.id AS enrollment_id, s.id AS student_id, s.full_name AS student_name,
           s.record_book, gr.id AS group_id, gr.name AS group_name,
           sub.id AS subject_id, sub.name AS subject_name, sub.semester,
           ROUND(AVG(g.value),2) AS average, COUNT(g.id) AS assessed_count,
           SUM(CASE WHEN g.value=2 THEN 1 ELSE 0 END) AS debt_count
    FROM enrollments e
    JOIN students s ON s.id=e.student_id
    JOIN groups gr ON gr.id=s.group_id
    JOIN subjects sub ON sub.id=e.subject_id
    LEFT JOIN latest g ON g.enrollment_id=e.id
    WHERE (%s::integer IS NULL OR gr.id=%s) AND (%s::integer IS NULL OR sub.semester=%s)
    GROUP BY e.id, s.id, gr.id, sub.id
    ORDER BY gr.name, s.full_name, sub.name
    """
    rows = [dict(r) for r in db.execute(sql, (group_id, group_id, semester, semester))]
    for row in rows:
        if row["average"] is not None:
            row["average"] = float(row["average"])
    return rows
