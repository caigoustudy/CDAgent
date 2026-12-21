package com.cdagent.security;

import java.util.regex.Pattern;

/**
 * 诊断附件前置脱敏器：防止日志/配置文件/SQL 中的明文凭据外泄至云端大模型。
 */
public final class SensitiveDataMasker {

    private static final Pattern KV_SECRET_PATTERN = Pattern.compile(
            "(?i)(\\b(?:password|passwd|pwd|secret|api[_-]?key|access[_-]?key|private[_-]?key|client[_-]?secret|db_pass)\\b\\s*[:=]\\s*[\"']?)([^\\s\"',;}\\]]+)");

    private static final Pattern BEARER_PATTERN = Pattern.compile(
            "(?i)(Authorization\\s*[:=]\\s*Bearer\\s+)([A-Za-z0-9._~+/=-]+)");

    private static final Pattern SK_KEY_PATTERN = Pattern.compile(
            "\\b(sk-[A-Za-z0-9_-]{16,})\\b");

    private static final Pattern JDBC_PASSWORD_PATTERN = Pattern.compile(
            "(?i)(password=)([^&\\s\"']+)");

    private SensitiveDataMasker() {}

    public static String mask(String input) {
        if (input == null || input.isBlank()) {
            return input;
        }
        String result = KV_SECRET_PATTERN.matcher(input).replaceAll("$1***MASKED***");
        result = BEARER_PATTERN.matcher(result).replaceAll("$1***MASKED***");
        result = SK_KEY_PATTERN.matcher(result).replaceAll("sk-***MASKED***");
        result = JDBC_PASSWORD_PATTERN.matcher(result).replaceAll("$1***MASKED***");
        return result;
    }
}
