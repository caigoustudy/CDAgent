package com.cdagent.security;

import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;
import org.springframework.web.servlet.HandlerInterceptor;

/**
 * 统一鉴权与 AI 高成本接口轻量限流拦截器。
 */
@Component
public class AuthInterceptor implements HandlerInterceptor {

    private static final long WINDOW_MILLIS = 60_000L;

    private final AuthTokenService authTokenService;
    private final int aiRateLimitPerMinute;
    private final Map<String, Deque<Long>> requestWindows = new ConcurrentHashMap<>();

    public AuthInterceptor(
            AuthTokenService authTokenService,
            @Value("${cdagent.security.ai-rate-limit-per-minute:15}") int aiRateLimitPerMinute) {
        this.authTokenService = authTokenService;
        this.aiRateLimitPerMinute = Math.max(1, aiRateLimitPerMinute);
    }

    @Override
    public boolean preHandle(
            HttpServletRequest request,
            HttpServletResponse response,
            Object handler) throws Exception {
        if ("OPTIONS".equalsIgnoreCase(request.getMethod())) {
            return true;
        }

        String uri = request.getRequestURI();
        if (uri.startsWith("/api/v1/auth/") || "/api/v1/health".equals(uri)) {
            return true;
        }

        if (authTokenService.isAuthEnabled()) {
            String token = authTokenService.extractBearerToken(request.getHeader("Authorization"));
            if (!authTokenService.verifyToken(token)) {
                writeJsonError(response, 401, "未登录或登录已过期，请先输入访问密码");
                return false;
            }
        }

        if (isHighCostAiEndpoint(request.getMethod(), uri)) {
            String clientIp = resolveClientIp(request);
            if (!allowRequest(clientIp)) {
                writeJsonError(response, 429, "AI 接口调用过于频繁，请 1 分钟后再试");
                return false;
            }
        }

        return true;
    }

    private boolean isHighCostAiEndpoint(String method, String uri) {
        if (!"POST".equalsIgnoreCase(method)) {
            return false;
        }
        return "/api/v1/chat/stream".equals(uri)
                || "/api/v1/interview/questions/generate".equals(uri)
                || (uri.startsWith("/api/v1/interview/questions/") && uri.endsWith("/regenerate"));
    }

    private boolean allowRequest(String key) {
        long now = System.currentTimeMillis();
        Deque<Long> timestamps = requestWindows.computeIfAbsent(key, k -> new ArrayDeque<>());
        synchronized (timestamps) {
            while (!timestamps.isEmpty() && now - timestamps.peekFirst() > WINDOW_MILLIS) {
                timestamps.pollFirst();
            }
            if (timestamps.size() >= aiRateLimitPerMinute) {
                return false;
            }
            timestamps.addLast(now);
            return true;
        }
    }

    private String resolveClientIp(HttpServletRequest request) {
        String forwarded = request.getHeader("X-Forwarded-For");
        if (forwarded != null && !forwarded.isBlank()) {
            return forwarded.split(",")[0].trim();
        }
        String realIp = request.getHeader("X-Real-IP");
        if (realIp != null && !realIp.isBlank()) {
            return realIp.trim();
        }
        return request.getRemoteAddr();
    }

    private void writeJsonError(HttpServletResponse response, int status, String message) throws IOException {
        response.setStatus(status);
        response.setCharacterEncoding(StandardCharsets.UTF_8.name());
        response.setContentType("application/json;charset=UTF-8");
        String escaped = message.replace("\"", "\\\"");
        response.getWriter().write(
                "{\"code\":" + status + ",\"message\":\"" + escaped + "\",\"data\":null}");
    }
}
