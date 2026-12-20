package com.cdagent.dto;

import jakarta.validation.constraints.NotBlank;
import java.util.List;

public record ChatStreamRequest(
        Long conversationId,
        @NotBlank(message = "提问内容不能为空") String message,
        List<Long> kbIds,
        String attachmentText,
        String attachmentType
) {
}
