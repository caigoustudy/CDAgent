package com.cdagent.dto;

import jakarta.validation.constraints.NotBlank;

public record CreateKbRequest(
        @NotBlank(message = "知识库名称不能为空") String name,
        @NotBlank(message = "领域标签不能为空") String domain,
        String description
) {
}
