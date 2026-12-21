package com.cdagent.dto;

public record UpdateInterviewQuestionRequest(
        String question,
        String category,
        String difficulty,
        String tags,
        String detailedAnalysis,
        String reciteAnswer,
        String masteryStatus
) {
}
