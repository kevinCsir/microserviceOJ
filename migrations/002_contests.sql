CREATE TABLE IF NOT EXISTS contests (
    contest_id BIGINT PRIMARY KEY AUTO_INCREMENT,
    contest_name VARCHAR(128) NOT NULL,
    start_time DATETIME NOT NULL,
    end_time DATETIME NOT NULL,
    contest_info MEDIUMBLOB NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CHECK (start_time < end_time),
    INDEX idx_contests_name (contest_name),
    INDEX idx_contests_start (start_time),
    INDEX idx_contests_end (end_time)
);

CREATE TABLE IF NOT EXISTS contest_users (
    contest_id BIGINT NOT NULL,
    user_id BIGINT NOT NULL,
    contest_user_info MEDIUMBLOB,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (contest_id, user_id),
    INDEX idx_contest_users_user (user_id, contest_id),
    FOREIGN KEY (contest_id) REFERENCES contests(contest_id),
    FOREIGN KEY (user_id) REFERENCES users(user_id)
);

ALTER TABLE tasks
    ADD COLUMN contest_id BIGINT NULL,
    ADD COLUMN difficulty INT NULL,
    ADD INDEX idx_tasks_contest_id (contest_id),
    ADD INDEX idx_tasks_difficulty (difficulty),
    ADD CONSTRAINT fk_tasks_contest FOREIGN KEY (contest_id) REFERENCES contests(contest_id);
