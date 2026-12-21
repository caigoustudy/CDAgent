package com.cdagent.dto;

import jakarta.validation.constraints.NotBlank;

public record CreateInterviewQuestionRequest(
        @NotBlank(message = "面试题目不能为空") String question,
        String category,
        String difficulty
) {
}
