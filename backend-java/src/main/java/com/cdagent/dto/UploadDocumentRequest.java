package com.cdagent.dto;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

public record UploadDocumentRequest(
        @NotNull(message = "kbId 不能为空") Long kbId,
        @NotBlank(message = "文档标题不能为空") String title,
        String docType,
        @NotBlank(message = "文档正文不能为空") String content
) {
}
