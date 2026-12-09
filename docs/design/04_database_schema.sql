-- ============================================================================
-- 智慧课堂考勤与教学管理信息系统 — MySQL 8.0 物理数据库设计 DDL (V2.0 3NF)
-- 数据库引擎: InnoDB | 字符集: utf8mb4 | 排序规则: utf8mb4_0900_ai_ci
-- 核心原则:
--   1. 全表采用无业务含义代理主键 id (BIGINT UNSIGNED AUTO_INCREMENT)
--   2. 所有业务编码采用 UNIQUE VARCHAR，绝不使用 INT 存储编号防止溢出丢零
--   3. 全量显式外键、CHECK 约束、联合唯一约束与中文 COMMENT
--   4. 核心业务表支持 deleted_at 软删除回收站机制
-- ============================================================================

CREATE DATABASE IF NOT EXISTS `smart_attendance`
  DEFAULT CHARACTER SET utf8mb4
  DEFAULT COLLATE utf8mb4_0900_ai_ci;

USE `smart_attendance`;

SET NAMES utf8mb4;
SET FOREIGN_KEY_CHECKS = 0;

-- ============================================================================
-- 域一：统一身份与组织档案域（5 张表）
-- ============================================================================

-- 1. 用户账号表 (D01)
CREATE TABLE `users` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '物理代理主键',
  `username` VARCHAR(64) NOT NULL COMMENT '登录账号（管理员自定义，师生默认与工号/学号一致）',
  `password_hash` VARCHAR(255) NOT NULL COMMENT 'bcrypt 加盐密码哈希',
  `role` VARCHAR(16) NOT NULL COMMENT '系统角色：admin / teacher / student',
  `display_name` VARCHAR(64) NOT NULL COMMENT '界面展示姓名',
  `email` VARCHAR(128) DEFAULT NULL COMMENT '电子邮箱',
  `phone` VARCHAR(24) DEFAULT NULL COMMENT '联系电话',
  `is_active` TINYINT(1) NOT NULL DEFAULT 1 COMMENT '是否启用：1启用 0停用',
  `last_login_at` DATETIME DEFAULT NULL COMMENT '最后登录时间',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  `deleted_at` DATETIME DEFAULT NULL COMMENT '软删除时间戳（NULL表示有效）',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_users_username` (`username`),
  KEY `idx_users_role_active` (`role`, `is_active`),
  CONSTRAINT `chk_users_role` CHECK (`role` IN ('admin', 'teacher', 'student'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='统一用户账号与认证表';

-- 2. 院系表 (D02)
CREATE TABLE `departments` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '物理代理主键',
  `dept_code` VARCHAR(16) NOT NULL COMMENT '院系编码（CD02，如 CS01）',
  `dept_name` VARCHAR(64) NOT NULL COMMENT '院系名称',
  `description` VARCHAR(255) DEFAULT NULL COMMENT '院系简介',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  `deleted_at` DATETIME DEFAULT NULL COMMENT '软删除时间戳',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_departments_code` (`dept_code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='高校院系组织表';

-- 3. 行政班表 (D02)
CREATE TABLE `admin_classes` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '物理代理主键',
  `class_code` VARCHAR(24) NOT NULL COMMENT '行政班编码（CD03，如 CS2401）',
  `class_name` VARCHAR(64) NOT NULL COMMENT '行政班名称（如 计算机2401班）',
  `department_id` BIGINT UNSIGNED NOT NULL COMMENT '所属院系ID',
  `grade_year` SMALLINT UNSIGNED NOT NULL COMMENT '入学年级（如 2024）',
  `major_name` VARCHAR(64) NOT NULL COMMENT '专业名称',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  `deleted_at` DATETIME DEFAULT NULL COMMENT '软删除时间戳',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_admin_classes_code` (`class_code`),
  KEY `idx_admin_classes_dept_grade` (`department_id`, `grade_year`),
  CONSTRAINT `fk_admin_classes_dept` FOREIGN KEY (`department_id`) REFERENCES `departments` (`id`) ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='行政班基础表';

-- 4. 教师档案表 (D02)
CREATE TABLE `teachers` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '物理代理主键',
  `user_id` BIGINT UNSIGNED NOT NULL COMMENT '关联统一账号ID',
  `teacher_no` VARCHAR(16) NOT NULL COMMENT '教师工号（CD06，固定8位如 T2021005）',
  `teacher_name` VARCHAR(64) NOT NULL COMMENT '教师姓名',
  `department_id` BIGINT UNSIGNED NOT NULL COMMENT '所属院系ID',
  `title` VARCHAR(32) DEFAULT NULL COMMENT '职称（助教/讲师/副教授/教授）',
  `gender` VARCHAR(8) DEFAULT NULL COMMENT '性别（male/female/other）',
  `office_location` VARCHAR(64) DEFAULT NULL COMMENT '办公地点',
  `bio` VARCHAR(500) DEFAULT NULL COMMENT '教师简介与研究方向',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  `deleted_at` DATETIME DEFAULT NULL COMMENT '软删除时间戳',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_teachers_no` (`teacher_no`),
  UNIQUE KEY `uk_teachers_user` (`user_id`),
  KEY `idx_teachers_dept` (`department_id`),
  CONSTRAINT `fk_teachers_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON UPDATE CASCADE ON DELETE RESTRICT,
  CONSTRAINT `fk_teachers_dept` FOREIGN KEY (`department_id`) REFERENCES `departments` (`id`) ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='教师档案表';

-- 5. 学生档案表 (D02)
CREATE TABLE `students` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '物理代理主键',
  `user_id` BIGINT UNSIGNED NOT NULL COMMENT '关联统一账号ID',
  `student_no` VARCHAR(16) NOT NULL COMMENT '学生学号（CD07，固定10位字符串如 2024010101）',
  `student_name` VARCHAR(64) NOT NULL COMMENT '学生姓名',
  `department_id` BIGINT UNSIGNED NOT NULL COMMENT '所属院系ID',
  `admin_class_id` BIGINT UNSIGNED NOT NULL COMMENT '所属行政班ID',
  `gender` VARCHAR(8) DEFAULT NULL COMMENT '性别（male/female/other）',
  `enrollment_year` SMALLINT UNSIGNED NOT NULL COMMENT '入学年份',
  `academic_status` VARCHAR(20) NOT NULL DEFAULT 'enrolled' COMMENT '学籍状态：enrolled在读 / suspended休学 / graduated毕业 / withdrawn退学',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  `deleted_at` DATETIME DEFAULT NULL COMMENT '软删除时间戳',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_students_no` (`student_no`),
  UNIQUE KEY `uk_students_user` (`user_id`),
  KEY `idx_students_class` (`admin_class_id`),
  KEY `idx_students_dept_status` (`department_id`, `academic_status`),
  CONSTRAINT `fk_students_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON UPDATE CASCADE ON DELETE RESTRICT,
  CONSTRAINT `fk_students_dept` FOREIGN KEY (`department_id`) REFERENCES `departments` (`id`) ON UPDATE CASCADE ON DELETE RESTRICT,
  CONSTRAINT `fk_students_class` FOREIGN KEY (`admin_class_id`) REFERENCES `admin_classes` (`id`) ON UPDATE CASCADE ON DELETE RESTRICT,
  CONSTRAINT `chk_students_status` CHECK (`academic_status` IN ('enrolled', 'suspended', 'graduated', 'withdrawn'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='学生档案表';

-- ============================================================================
-- 域二：学期与教学组织域（8 张表）
-- ============================================================================

-- 6. 学期主表 (D03)
CREATE TABLE `terms` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '物理代理主键',
  `term_code` VARCHAR(16) NOT NULL COMMENT '学期编码（CD01，如 2025-2026-2）',
  `term_name` VARCHAR(64) NOT NULL COMMENT '学期中文名称（如 2025-2026学年春季学期）',
  `start_date` DATE NOT NULL COMMENT '开学日期（周一）',
  `end_date` DATE NOT NULL COMMENT '结课日期',
  `total_weeks` TINYINT UNSIGNED NOT NULL COMMENT '学期总教学周数',
  `status` VARCHAR(16) NOT NULL DEFAULT 'planned' COMMENT '学期状态：planned筹备中 / active进行中 / archived已归档',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  `deleted_at` DATETIME DEFAULT NULL COMMENT '软删除时间戳',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_terms_code` (`term_code`),
  KEY `idx_terms_status` (`status`),
  CONSTRAINT `chk_terms_dates` CHECK (`end_date` > `start_date`),
  CONSTRAINT `chk_terms_status` CHECK (`status` IN ('planned', 'active', 'archived'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='学期基础信息表';

-- 7. 校历特殊日表 (D03)
CREATE TABLE `term_calendar_overrides` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '物理代理主键',
  `term_id` BIGINT UNSIGNED NOT NULL COMMENT '所属学期ID',
  `calendar_date` DATE NOT NULL COMMENT '具体日期',
  `day_type` VARCHAR(24) NOT NULL COMMENT '日类型：holiday节假日 / makeup_workday调休补班 / exam_day考试活动日',
  `follow_weekday` TINYINT UNSIGNED DEFAULT NULL COMMENT '调休补上星期几课表（1-7，仅 makeup_workday 有效）',
  `label` VARCHAR(64) NOT NULL COMMENT '标注名称（如 劳动节假期、五一调休补周三课）',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_term_cal_date` (`term_id`, `calendar_date`),
  CONSTRAINT `fk_term_cal_term` FOREIGN KEY (`term_id`) REFERENCES `terms` (`id`) ON UPDATE CASCADE ON DELETE CASCADE,
  CONSTRAINT `chk_term_cal_type` CHECK (`day_type` IN ('holiday', 'makeup_workday', 'exam_day')),
  CONSTRAINT `chk_term_cal_follow` CHECK (`follow_weekday` IS NULL OR (`follow_weekday` BETWEEN 1 AND 7))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='学期校历节假日与调休覆盖表';

-- 8. 课程主数据表 (D04)
CREATE TABLE `courses` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '物理代理主键',
  `course_code` VARCHAR(24) NOT NULL COMMENT '课程主编码（CD04，跨学期稳定复用，如 CS01-B001）',
  `course_name` VARCHAR(100) NOT NULL COMMENT '课程名称',
  `department_id` BIGINT UNSIGNED NOT NULL COMMENT '开课院系ID',
  `course_type` VARCHAR(16) NOT NULL DEFAULT 'required' COMMENT '课程性质：required必修 / elective选修 / practice实践',
  `credits` DECIMAL(3,1) NOT NULL DEFAULT 2.0 COMMENT '学分',
  `total_hours` SMALLINT UNSIGNED NOT NULL DEFAULT 32 COMMENT '总学时',
  `description` VARCHAR(500) DEFAULT NULL COMMENT '课程大纲简介',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  `deleted_at` DATETIME DEFAULT NULL COMMENT '软删除时间戳',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_courses_code` (`course_code`),
  KEY `idx_courses_dept` (`department_id`),
  CONSTRAINT `fk_courses_dept` FOREIGN KEY (`department_id`) REFERENCES `departments` (`id`) ON UPDATE CASCADE ON DELETE RESTRICT,
  CONSTRAINT `chk_courses_type` CHECK (`course_type` IN ('required', 'elective', 'practice')),
  CONSTRAINT `chk_courses_credits` CHECK (`credits` > 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='课程主数据表（跨学期复用）';

-- 9. 教学班表 (D04，核心业务枢纽：解耦课程与班级/师生多对多关系)
CREATE TABLE `teaching_classes` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '物理代理主键',
  `class_instance_code` VARCHAR(40) NOT NULL COMMENT '教学班编码（CD05，如 2025-2026-2-CS01-B001-01）',
  `term_id` BIGINT UNSIGNED NOT NULL COMMENT '开课学期ID',
  `course_id` BIGINT UNSIGNED NOT NULL COMMENT '关联课程主数据ID',
  `display_name` VARCHAR(120) NOT NULL COMMENT '教学班展示名（如 数据结构-计科2401/2402合班）',
  `capacity` SMALLINT UNSIGNED NOT NULL DEFAULT 60 COMMENT '选课容量上限',
  `warning_threshold` DECIMAL(5,2) NOT NULL DEFAULT 80.00 COMMENT '低出勤率预警阈值（百分比，默认80.00）',
  `status` VARCHAR(16) NOT NULL DEFAULT 'active' COMMENT '教学班状态：active开课中 / closed已结课',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  `deleted_at` DATETIME DEFAULT NULL COMMENT '软删除时间戳',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_tc_code` (`class_instance_code`),
  KEY `idx_tc_term_course` (`term_id`, `course_id`),
  CONSTRAINT `fk_tc_term` FOREIGN KEY (`term_id`) REFERENCES `terms` (`id`) ON UPDATE CASCADE ON DELETE RESTRICT,
  CONSTRAINT `fk_tc_course` FOREIGN KEY (`course_id`) REFERENCES `courses` (`id`) ON UPDATE CASCADE ON DELETE RESTRICT,
  CONSTRAINT `chk_tc_threshold` CHECK (`warning_threshold` >= 0 AND `warning_threshold` <= 100),
  CONSTRAINT `chk_tc_status` CHECK (`status` IN ('active', 'closed'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='教学班表（支持合班授课与跨专业选修）';

-- 10. 教学班-教师关联表 (D04，支持一课多师：主讲/实验/助教)
CREATE TABLE `teaching_class_teachers` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '物理代理主键',
  `teaching_class_id` BIGINT UNSIGNED NOT NULL COMMENT '教学班ID',
  `teacher_id` BIGINT UNSIGNED NOT NULL COMMENT '授课教师ID',
  `teacher_role` VARCHAR(16) NOT NULL DEFAULT 'primary' COMMENT '授课角色：primary主讲 / lab实验 / assistant助教',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_tct_class_teacher` (`teaching_class_id`, `teacher_id`),
  KEY `idx_tct_teacher` (`teacher_id`),
  CONSTRAINT `fk_tct_class` FOREIGN KEY (`teaching_class_id`) REFERENCES `teaching_classes` (`id`) ON UPDATE CASCADE ON DELETE CASCADE,
  CONSTRAINT `fk_tct_teacher` FOREIGN KEY (`teacher_id`) REFERENCES `teachers` (`id`) ON UPDATE CASCADE ON DELETE RESTRICT,
  CONSTRAINT `chk_tct_role` CHECK (`teacher_role` IN ('primary', 'lab', 'assistant'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='教学班与授课教师多对多关联表';

-- 11. 教学班选课名单表 (D06，彻底解决原表学生只能选1门课的1NF缺陷)
CREATE TABLE `enrollments` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '物理代理主键',
  `teaching_class_id` BIGINT UNSIGNED NOT NULL COMMENT '教学班ID',
  `student_id` BIGINT UNSIGNED NOT NULL COMMENT '学生ID',
  `enroll_status` VARCHAR(16) NOT NULL DEFAULT 'active' COMMENT '选课状态：active在册 / dropped已退选 / audit旁听',
  `enrolled_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '选课入班时间',
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_enroll_class_student` (`teaching_class_id`, `student_id`),
  KEY `idx_enroll_student_status` (`student_id`, `enroll_status`),
  CONSTRAINT `fk_enroll_class` FOREIGN KEY (`teaching_class_id`) REFERENCES `teaching_classes` (`id`) ON UPDATE CASCADE ON DELETE CASCADE,
  CONSTRAINT `fk_enroll_student` FOREIGN KEY (`student_id`) REFERENCES `students` (`id`) ON UPDATE CASCADE ON DELETE RESTRICT,
  CONSTRAINT `chk_enroll_status` CHECK (`enroll_status` IN ('active', 'dropped', 'audit'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='教学班学生选课名单多对多关联表';

-- 12. 周课表规则表 (D05，支持起止周、单双周、连堂节次与三维度冲突检测)
CREATE TABLE `schedule_slots` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '物理代理主键',
  `teaching_class_id` BIGINT UNSIGNED NOT NULL COMMENT '教学班ID',
  `weekday` TINYINT UNSIGNED NOT NULL COMMENT '星期几（1=周一 ... 7=周日）',
  `start_period` TINYINT UNSIGNED NOT NULL COMMENT '开始节次（1-14）',
  `end_period` TINYINT UNSIGNED NOT NULL COMMENT '结束节次（1-14）',
  `start_week` TINYINT UNSIGNED NOT NULL COMMENT '起始教学周',
  `end_week` TINYINT UNSIGNED NOT NULL COMMENT '结束教学周',
  `week_parity` VARCHAR(8) NOT NULL DEFAULT 'all' COMMENT '单双周规则：all每周 / odd单周 / even双周',
  `classroom` VARCHAR(64) NOT NULL COMMENT '上课教室（如 信息楼-A301）',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  `deleted_at` DATETIME DEFAULT NULL COMMENT '软删除时间戳',
  PRIMARY KEY (`id`),
  KEY `idx_slots_class` (`teaching_class_id`),
  KEY `idx_slots_room_time` (`classroom`, `weekday`, `start_period`, `end_period`),
  CONSTRAINT `fk_slots_class` FOREIGN KEY (`teaching_class_id`) REFERENCES `teaching_classes` (`id`) ON UPDATE CASCADE ON DELETE CASCADE,
  CONSTRAINT `chk_slots_weekday` CHECK (`weekday` BETWEEN 1 AND 7),
  CONSTRAINT `chk_slots_periods` CHECK (`start_period` >= 1 AND `end_period` <= 14 AND `start_period` <= `end_period`),
  CONSTRAINT `chk_slots_weeks` CHECK (`start_week` >= 1 AND `start_week` <= `end_week`),
  CONSTRAINT `chk_slots_parity` CHECK (`week_parity` IN ('all', 'odd', 'even'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='周课表排课规则表';

-- 13. 临时调停补课记录表 (D05)
CREATE TABLE `schedule_adjustments` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '物理代理主键',
  `teaching_class_id` BIGINT UNSIGNED NOT NULL COMMENT '教学班ID',
  `schedule_slot_id` BIGINT UNSIGNED DEFAULT NULL COMMENT '关联原排课规则ID（补课时可为空）',
  `adjust_type` VARCHAR(16) NOT NULL COMMENT '异动类型：cancel停课 / reschedule调课 / makeup补课',
  `original_date` DATE DEFAULT NULL COMMENT '原上课日期',
  `new_date` DATE DEFAULT NULL COMMENT '新上课日期',
  `new_start_period` TINYINT UNSIGNED DEFAULT NULL COMMENT '新开始节次',
  `new_end_period` TINYINT UNSIGNED DEFAULT NULL COMMENT '新结束节次',
  `new_classroom` VARCHAR(64) DEFAULT NULL COMMENT '新教室',
  `reason` VARCHAR(255) NOT NULL COMMENT '调停补课说明',
  `created_by` BIGINT UNSIGNED NOT NULL COMMENT '发起人用户ID',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  PRIMARY KEY (`id`),
  KEY `idx_adj_class_date` (`teaching_class_id`, `original_date`, `new_date`),
  CONSTRAINT `fk_adj_class` FOREIGN KEY (`teaching_class_id`) REFERENCES `teaching_classes` (`id`) ON UPDATE CASCADE ON DELETE CASCADE,
  CONSTRAINT `fk_adj_slot` FOREIGN KEY (`schedule_slot_id`) REFERENCES `schedule_slots` (`id`) ON UPDATE CASCADE ON DELETE SET NULL,
  CONSTRAINT `fk_adj_user` FOREIGN KEY (`created_by`) REFERENCES `users` (`id`) ON UPDATE CASCADE ON DELETE RESTRICT,
  CONSTRAINT `chk_adj_type` CHECK (`adjust_type` IN ('cancel', 'reschedule', 'makeup'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='临时调课、停课与补课异动表';

-- ============================================================================
-- 域三：动态考勤与业务闭环域（4 张表）
-- ============================================================================

-- 14. 课堂点名会话表 (D07)
CREATE TABLE `attendance_sessions` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '物理代理主键',
  `session_code` VARCHAR(24) NOT NULL COMMENT '点名会话编码（CD08，如 ATT20260508-K7M9P2）',
  `teaching_class_id` BIGINT UNSIGNED NOT NULL COMMENT '关联教学班ID',
  `schedule_slot_id` BIGINT UNSIGNED DEFAULT NULL COMMENT '关联排课槽ID（临时加课/抽查点名可为空）',
  `teacher_id` BIGINT UNSIGNED NOT NULL COMMENT '发起点名教师ID',
  `session_date` DATE NOT NULL COMMENT '考勤日期',
  `session_title` VARCHAR(120) NOT NULL COMMENT '点名场次标题（如 第8周周一第1-2节课堂点名）',
  `qr_secret` VARCHAR(64) NOT NULL COMMENT 'HMAC-SHA256 动态二维码独立随机密钥',
  `qr_refresh_seconds` SMALLINT UNSIGNED NOT NULL DEFAULT 15 COMMENT '动态二维码刷新周期（秒）',
  `passcode` VARCHAR(8) DEFAULT NULL COMMENT '可选4~6位课堂随机口令',
  `geofence_enabled` TINYINT(1) NOT NULL DEFAULT 0 COMMENT '是否启用地理围栏校验',
  `geofence_lat` DECIMAL(10,7) DEFAULT NULL COMMENT '教室参考纬度',
  `geofence_lng` DECIMAL(10,7) DEFAULT NULL COMMENT '教室参考经度',
  `geofence_radius_m` SMALLINT UNSIGNED DEFAULT 150 COMMENT '允许签到半径（米）',
  `started_at` DATETIME NOT NULL COMMENT '点名开始时间（服务器权威时间）',
  `checkin_deadline_at` DATETIME NOT NULL COMMENT '正常签到截止时间',
  `late_deadline_at` DATETIME NOT NULL COMMENT '迟到签到截止时间',
  `ended_at` DATETIME DEFAULT NULL COMMENT '实际结束收口时间',
  `status` VARCHAR(16) NOT NULL DEFAULT 'open' COMMENT '会话状态：open进行中 / closed已结束 / cancelled已作废',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_sessions_code` (`session_code`),
  KEY `idx_sessions_class_date` (`teaching_class_id`, `session_date`),
  KEY `idx_sessions_teacher_status` (`teacher_id`, `status`),
  CONSTRAINT `fk_sessions_class` FOREIGN KEY (`teaching_class_id`) REFERENCES `teaching_classes` (`id`) ON UPDATE CASCADE ON DELETE RESTRICT,
  CONSTRAINT `fk_sessions_slot` FOREIGN KEY (`schedule_slot_id`) REFERENCES `schedule_slots` (`id`) ON UPDATE CASCADE ON DELETE SET NULL,
  CONSTRAINT `fk_sessions_teacher` FOREIGN KEY (`teacher_id`) REFERENCES `teachers` (`id`) ON UPDATE CASCADE ON DELETE RESTRICT,
  CONSTRAINT `chk_sessions_status` CHECK (`status` IN ('open', 'closed', 'cancelled')),
  CONSTRAINT `chk_sessions_times` CHECK (`started_at` < `checkin_deadline_at` AND `checkin_deadline_at` <= `late_deadline_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='课堂点名会话主表（支持动态防代签二维码策略）';

-- 15. 扫码原始流水与风控日志表 (D08)
CREATE TABLE `checkin_attempts` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '物理代理主键',
  `session_id` BIGINT UNSIGNED NOT NULL COMMENT '点名会话ID',
  `student_id` BIGINT UNSIGNED DEFAULT NULL COMMENT '关联学生ID（未匹配到学生档案时可为空）',
  `submitted_student_no` VARCHAR(32) DEFAULT NULL COMMENT '请求携带学号',
  `qr_time_slot` BIGINT UNSIGNED DEFAULT NULL COMMENT '扫码解析的动态二维码时间槽',
  `result_status` VARCHAR(16) NOT NULL COMMENT '校验结果：accepted通过 / rejected拒绝',
  `reject_reason` VARCHAR(40) NOT NULL DEFAULT 'NONE' COMMENT '拒绝原因标准枚举（NONE/QR_EXPIRED_OR_INVALID等）',
  `device_fingerprint` VARCHAR(128) DEFAULT NULL COMMENT '客户端设备指纹哈希（用于检测同机多账号代签）',
  `client_ip` VARCHAR(45) DEFAULT NULL COMMENT '客户端IP（兼容IPv4/IPv6）',
  `client_lat` DECIMAL(10,7) DEFAULT NULL COMMENT '客户端上报纬度',
  `client_lng` DECIMAL(10,7) DEFAULT NULL COMMENT '客户端上报经度',
  `user_agent` VARCHAR(255) DEFAULT NULL COMMENT '移动端浏览器UA',
  `attempted_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '服务器接收时间（权威时间）',
  PRIMARY KEY (`id`),
  KEY `idx_attempts_session_time` (`session_id`, `attempted_at`),
  KEY `idx_attempts_session_device` (`session_id`, `device_fingerprint`),
  KEY `idx_attempts_student` (`student_id`),
  CONSTRAINT `fk_attempts_session` FOREIGN KEY (`session_id`) REFERENCES `attendance_sessions` (`id`) ON UPDATE CASCADE ON DELETE CASCADE,
  CONSTRAINT `fk_attempts_student` FOREIGN KEY (`student_id`) REFERENCES `students` (`id`) ON UPDATE CASCADE ON DELETE SET NULL,
  CONSTRAINT `chk_attempts_result` CHECK (`result_status` IN ('accepted', 'rejected'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='学生扫码签到原始请求流水与防代签风控日志表';

-- 16. 正式考勤结果表 (D09，无冗余统计字段，联合唯一约束保障高并发幂等)
CREATE TABLE `attendance_records` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '物理代理主键',
  `session_id` BIGINT UNSIGNED NOT NULL COMMENT '点名会话ID',
  `student_id` BIGINT UNSIGNED NOT NULL COMMENT '学生ID',
  `status` VARCHAR(20) NOT NULL COMMENT '正式考勤状态：present正常 / late迟到 / excused_leave请假 / absent缺勤 / early_leave早退',
  `checkin_time` DATETIME DEFAULT NULL COMMENT '有效签到时间（服务器时间；缺勤/请假时为空）',
  `source` VARCHAR(24) NOT NULL DEFAULT 'qr_scan' COMMENT '记录来源：qr_scan扫码 / manual_teacher教师手改 / appeal_approved申诉通过 / auto_close结束自动判缺勤',
  `risk_flagged` TINYINT(1) NOT NULL DEFAULT 0 COMMENT '是否触发防代签风控关注标记',
  `remark` VARCHAR(255) DEFAULT NULL COMMENT '教师修改理由或风控备注',
  `modified_by` BIGINT UNSIGNED DEFAULT NULL COMMENT '最后人工修改人用户ID',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_records_session_student` (`session_id`, `student_id`),
  KEY `idx_records_student_status` (`student_id`, `status`),
  KEY `idx_records_session_status` (`session_id`, `status`),
  CONSTRAINT `fk_records_session` FOREIGN KEY (`session_id`) REFERENCES `attendance_sessions` (`id`) ON UPDATE CASCADE ON DELETE CASCADE,
  CONSTRAINT `fk_records_student` FOREIGN KEY (`student_id`) REFERENCES `students` (`id`) ON UPDATE CASCADE ON DELETE RESTRICT,
  CONSTRAINT `fk_records_modifier` FOREIGN KEY (`modified_by`) REFERENCES `users` (`id`) ON UPDATE CASCADE ON DELETE SET NULL,
  CONSTRAINT `chk_records_status` CHECK (`status` IN ('present', 'late', 'excused_leave', 'absent', 'early_leave')),
  CONSTRAINT `chk_records_source` CHECK (`source` IN ('qr_scan', 'manual_teacher', 'appeal_approved', 'auto_close'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='课堂正式考勤结果表（单会话单学生唯一）';

-- 17. 请假与补签申诉表 (D10)
CREATE TABLE `leave_appeals` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '物理代理主键',
  `teaching_class_id` BIGINT UNSIGNED NOT NULL COMMENT '所属教学班ID',
  `session_id` BIGINT UNSIGNED DEFAULT NULL COMMENT '关联点名会话ID（课后补签必填，课前请假可空）',
  `student_id` BIGINT UNSIGNED NOT NULL COMMENT '申请学生ID',
  `appeal_type` VARCHAR(24) NOT NULL COMMENT '申诉类型：leave课前请假 / makeup_checkin课后补签申诉',
  `target_date` DATE NOT NULL COMMENT '请假或补签对应上课日期',
  `reason` VARCHAR(500) NOT NULL COMMENT '请假/补签原因说明',
  `attachment_url` VARCHAR(255) DEFAULT NULL COMMENT '证明材料附件路径（假条/病历图等）',
  `status` VARCHAR(16) NOT NULL DEFAULT 'pending' COMMENT '审批状态：pending待审 / approved通过 / rejected驳回 / withdrawn撤回',
  `reviewer_id` BIGINT UNSIGNED DEFAULT NULL COMMENT '审批人用户ID',
  `review_comment` VARCHAR(255) DEFAULT NULL COMMENT '审批意见',
  `reviewed_at` DATETIME DEFAULT NULL COMMENT '审批时间',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '提交时间',
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  PRIMARY KEY (`id`),
  KEY `idx_appeals_class_status` (`teaching_class_id`, `status`),
  KEY `idx_appeals_student` (`student_id`, `status`),
  CONSTRAINT `fk_appeals_class` FOREIGN KEY (`teaching_class_id`) REFERENCES `teaching_classes` (`id`) ON UPDATE CASCADE ON DELETE CASCADE,
  CONSTRAINT `fk_appeals_session` FOREIGN KEY (`session_id`) REFERENCES `attendance_sessions` (`id`) ON UPDATE CASCADE ON DELETE SET NULL,
  CONSTRAINT `fk_appeals_student` FOREIGN KEY (`student_id`) REFERENCES `students` (`id`) ON UPDATE CASCADE ON DELETE RESTRICT,
  CONSTRAINT `fk_appeals_reviewer` FOREIGN KEY (`reviewer_id`) REFERENCES `users` (`id`) ON UPDATE CASCADE ON DELETE SET NULL,
  CONSTRAINT `chk_appeals_type` CHECK (`appeal_type` IN ('leave', 'makeup_checkin')),
  CONSTRAINT `chk_appeals_status` CHECK (`status` IN ('pending', 'approved', 'rejected', 'withdrawn'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='学生请假与补签申诉审批表';

-- ============================================================================
-- 域四：全站操作审计追溯表（D10，第 18 张基础设施表）
-- ============================================================================

CREATE TABLE `audit_logs` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '物理代理主键',
  `operator_id` BIGINT UNSIGNED DEFAULT NULL COMMENT '操作人用户ID（系统任务可为空）',
  `operator_role` VARCHAR(16) DEFAULT NULL COMMENT '操作时角色快照',
  `module` VARCHAR(40) NOT NULL COMMENT '所属模块（auth/student/schedule/attendance/import/backup等）',
  `action` VARCHAR(40) NOT NULL COMMENT '操作动作（create/update/soft_delete/restore/override_attendance/import_excel/backup）',
  `target_table` VARCHAR(64) NOT NULL COMMENT '目标表名',
  `target_id` BIGINT UNSIGNED DEFAULT NULL COMMENT '目标记录ID',
  `summary` VARCHAR(255) NOT NULL COMMENT '通俗中文操作摘要（方便非技术管理员阅读）',
  `before_json` JSON DEFAULT NULL COMMENT '变更前关键字段快照',
  `after_json` JSON DEFAULT NULL COMMENT '变更后关键字段快照',
  `client_ip` VARCHAR(45) DEFAULT NULL COMMENT '操作来源IP',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '操作时间',
  PRIMARY KEY (`id`),
  KEY `idx_audit_module_time` (`module`, `created_at`),
  KEY `idx_audit_operator` (`operator_id`, `created_at`),
  KEY `idx_audit_target` (`target_table`, `target_id`),
  CONSTRAINT `fk_audit_operator` FOREIGN KEY (`operator_id`) REFERENCES `users` (`id`) ON UPDATE CASCADE ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='全站关键操作审计日志表';

SET FOREIGN_KEY_CHECKS = 1;
