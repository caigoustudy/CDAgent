package com.cdagent.security;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.time.Instant;
import java.util.Base64;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;

/**
 * 面向个人云服务器部署的轻量单人无状态鉴权服务（HMAC-SHA256）。
 * 当 APP_ACCESS_PASSWORD 留空时自动关闭鉴权，方便本地开发免登录。
 */
@Service
public class AuthTokenService {

    private static final int MAX_LOGIN_FAILURES = 5;
    private static final long LOCK_SECONDS = 300;

    private final String accessPassword;
    private final byte[] signingKey;
    private final long tokenTtlSeconds;

    private final Map<String, LoginAttempt> loginAttempts = new ConcurrentHashMap<>();

    public AuthTokenService(
            @Value("${cdagent.security.access-password:}") String accessPassword,
            @Value("${cdagent.security.token-secret:}") String tokenSecret,
            @Value("${cdagent.security.token-ttl-hours:168}") long tokenTtlHours) {
        this.accessPassword = accessPassword != null ? accessPassword.trim() : "";
        String effectiveSecret = (tokenSecret != null && !tokenSecret.isBlank())
                ? tokenSecret.trim()
                : ("cdagent-derived-secret:" + this.accessPassword);
        this.signingKey = effectiveSecret.getBytes(StandardCharsets.UTF_8);
        this.tokenTtlSeconds = Math.max(1, tokenTtlHours) * 3600L;
    }

    public boolean isAuthEnabled() {
        return !accessPassword.isEmpty();
    }

    public long getTokenTtlSeconds() {
        return tokenTtlSeconds;
    }

    public boolean isIpLocked(String clientIp) {
        LoginAttempt attempt = loginAttempts.get(clientIp);
        if (attempt == null) {
            return false;
        }
        long now = Instant.now().getEpochSecond();
        if (attempt.lockedUntil > now) {
            return true;
        }
        if (attempt.lockedUntil > 0 && attempt.lockedUntil <= now) {
            loginAttempts.remove(clientIp);
        }
        return false;
    }

    public void recordLoginFailure(String clientIp) {
        long now = Instant.now().getEpochSecond();
        loginAttempts.compute(clientIp, (k, existing) -> {
            int count = (existing == null || existing.lockedUntil <= now && existing.failures >= MAX_LOGIN_FAILURES)
                    ? 1
                    : existing.failures + 1;
            long lockedUntil = count >= MAX_LOGIN_FAILURES ? now + LOCK_SECONDS : 0L;
            return new LoginAttempt(count, lockedUntil);
        });
    }

    public void clearLoginFailures(String clientIp) {
        loginAttempts.remove(clientIp);
    }

    public boolean verifyPassword(String candidate) {
        if (!isAuthEnabled()) {
            return true;
        }
        if (candidate == null) {
            return false;
        }
        return MessageDigest.isEqual(
                accessPassword.getBytes(StandardCharsets.UTF_8),
                candidate.getBytes(StandardCharsets.UTF_8));
    }

    public String issueToken() {
        long expireAt = Instant.now().getEpochSecond() + tokenTtlSeconds;
        String payload = "owner:" + expireAt;
        String encodedPayload = Base64.getUrlEncoder().withoutPadding()
                .encodeToString(payload.getBytes(StandardCharsets.UTF_8));
        String signature = sign(encodedPayload);
        return encodedPayload + "." + signature;
    }

    public boolean verifyToken(String token) {
        if (!isAuthEnabled()) {
            return true;
        }
        if (token == null || token.isBlank()) {
            return false;
        }
        String[] parts = token.split("\\.");
        if (parts.length != 2) {
            return false;
        }
        String expectedSig = sign(parts[0]);
        if (!MessageDigest.isEqual(
                expectedSig.getBytes(StandardCharsets.UTF_8),
                parts[1].getBytes(StandardCharsets.UTF_8))) {
            return false;
        }
        try {
            String decoded = new String(Base64.getUrlDecoder().decode(parts[0]), StandardCharsets.UTF_8);
            String[] fields = decoded.split(":");
            if (fields.length != 2 || !"owner".equals(fields[0])) {
                return false;
            }
            long expireAt = Long.parseLong(fields[1]);
            return Instant.now().getEpochSecond() < expireAt;
        } catch (Exception ex) {
            return false;
        }
    }

    public String extractBearerToken(String authHeader) {
        if (authHeader == null || !authHeader.startsWith("Bearer ")) {
            return null;
        }
        return authHeader.substring(7).trim();
    }

    private String sign(String data) {
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(signingKey, "HmacSHA256"));
            byte[] raw = mac.doFinal(data.getBytes(StandardCharsets.UTF_8));
            return Base64.getUrlEncoder().withoutPadding().encodeToString(raw);
        } catch (Exception ex) {
            throw new IllegalStateException("HMAC-SHA256 签名失败", ex);
        }
    }

    private record LoginAttempt(int failures, long lockedUntil) {}
}
