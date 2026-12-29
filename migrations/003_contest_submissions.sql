ALTER TABLE submissions
    ADD COLUMN contest_id BIGINT NULL,
    ADD CONSTRAINT fk_submissions_contest FOREIGN KEY (contest_id) REFERENCES contests(contest_id);

UPDATE submissions AS s
JOIN tasks AS t ON t.task_id = s.task_id
JOIN contests AS c ON c.contest_id = t.contest_id
JOIN contest_users AS u ON u.contest_id = c.contest_id AND u.user_id = s.user_id
SET s.contest_id = c.contest_id
WHERE s.contest_id IS NULL
  AND s.created_at >= u.created_at
  AND s.created_at >= c.start_time AND s.created_at < c.end_time;

ALTER TABLE submissions
    ADD INDEX idx_submissions_contest_user_task (contest_id, user_id, task_id, record_id);
