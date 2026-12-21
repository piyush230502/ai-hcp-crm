-- Database and schema for AI-First CRM - HCP Module
-- Matches SQLAlchemy model: backend/app/db/models/interaction.py
--
-- For an existing database without the `title` column, run:
--   ALTER TABLE `interactions` ADD COLUMN `title` VARCHAR(120) NULL AFTER `id`;

CREATE DATABASE IF NOT EXISTS `ai_hcp_crm`
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE `ai_hcp_crm`;

CREATE TABLE IF NOT EXISTS `interactions` (
    `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    `title` VARCHAR(120) NULL,
    `hcp_name` VARCHAR(255) NOT NULL,
    `interaction_type` VARCHAR(50) NOT NULL,
    `interaction_date` DATE NOT NULL,
    `interaction_time` TIME NULL,
    `attendees` JSON NULL,
    `topics_discussed` TEXT NULL,
    `materials_shared` JSON NULL,
    `samples_distributed` JSON NULL,
    `hcp_sentiment` ENUM('Positive', 'Neutral', 'Negative') NULL,
    `outcomes` TEXT NULL,
    `follow_up_actions` TEXT NULL,
    `ai_summary` TEXT NULL,
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`),
    INDEX `idx_interactions_hcp_date` (`hcp_name`, `interaction_date`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
