package com.cdagent.controller;

import com.cdagent.common.ApiResponse;
import com.cdagent.security.AuthTokenService;
import jakarta.servlet.http.HttpServletRequest;
import java.util.Map;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/v1/auth")
public class AuthController {

    private final AuthTokenService authTokenService;

    public AuthController(AuthTokenService authTokenService) {
        this.authTokenService = authTokenService;
    }

    @GetMapping("/status")
    public ApiResponse<Map<String, Object>> status(HttpServletRequest request) {
        boolean authEnabled = authTokenService.isAuthEnabled();
        String token = authTokenService.extractBearerToken(request.getHeader("Authorization"));
        boolean authenticated = !authEnabled || authTokenService.verifyToken(token);
        return ApiResponse.ok(Map.of(
                "authEnabled", authEnabled,
                "authenticated", authenticated));
    }

    @PostMapping("/login")
    public ApiResponse<Map<String, Object>> login(
            @RequestBody(required = false) Map<String, String> body,
            HttpServletRequest request) {
        if (!authTokenService.isAuthEnabled()) {
            return ApiResponse.ok(Map.of(
                    "authEnabled", false,
                    "token", "",
                    "expiresInSeconds", 0));
        }

        String clientIp = resolveClientIp(request);
        if (authTokenService.isIpLocked(clientIp)) {
            return ApiResponse.fail(429, "密码连续错误次数过多，请 5 分钟后再试");
        }

        String password = body != null ? body.get("password") : null;
        if (!authTokenService.verifyPassword(password)) {
            authTokenService.recordLoginFailure(clientIp);
            return ApiResponse.fail(401, "访问密码错误");
        }

        authTokenService.clearLoginFailures(clientIp);
        String token = authTokenService.issueToken();
        return ApiResponse.ok(Map.of(
                "authEnabled", true,
                "token", token,
                "expiresInSeconds", authTokenService.getTokenTtlSeconds()));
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
}
