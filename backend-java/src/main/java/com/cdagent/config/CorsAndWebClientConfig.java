package com.cdagent.config;

import com.cdagent.security.AuthInterceptor;
import io.netty.channel.ChannelOption;
import java.time.Duration;
import java.util.Arrays;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.servlet.config.annotation.CorsRegistry;
import org.springframework.web.servlet.config.annotation.InterceptorRegistry;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;
import reactor.netty.http.client.HttpClient;

@Configuration
public class CorsAndWebClientConfig implements WebMvcConfigurer {

    private final AuthInterceptor authInterceptor;
    private final String[] allowedOriginPatterns;

    public CorsAndWebClientConfig(
            AuthInterceptor authInterceptor,
            @Value("${cdagent.security.allowed-origins:http://localhost:*,http://127.0.0.1:*}")
            String allowedOrigins) {
        this.authInterceptor = authInterceptor;
        this.allowedOriginPatterns = Arrays.stream(allowedOrigins.split(","))
                .map(String::trim)
                .filter(s -> !s.isEmpty())
                .toArray(String[]::new);
    }

    @Override
    public void addCorsMappings(CorsRegistry registry) {
        registry.addMapping("/api/**")
                .allowedOriginPatterns(allowedOriginPatterns)
                .allowedMethods("GET", "POST", "PUT", "DELETE", "OPTIONS")
                .allowedHeaders("*")
                .allowCredentials(true);
    }

    @Override
    public void addInterceptors(InterceptorRegistry registry) {
        registry.addInterceptor(authInterceptor)
                .addPathPatterns("/api/v1/**");
    }

    @Bean
    public WebClient pythonEngineWebClient(
            @Value("${cdagent.python-engine-url:http://127.0.0.1:8001}") String baseUrl,
            @Value("${cdagent.python-timeout-seconds:120}") long timeoutSeconds,
            @Value("${cdagent.internal-api-token:}") String internalApiToken) {
        HttpClient httpClient = HttpClient.create()
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 10_000)
                .responseTimeout(Duration.ofSeconds(Math.max(15, timeoutSeconds)));

        WebClient.Builder builder = WebClient.builder()
                .baseUrl(baseUrl)
                .clientConnector(new ReactorClientHttpConnector(httpClient))
                .codecs(cfg -> cfg.defaultCodecs().maxInMemorySize(8 * 1024 * 1024));

        if (internalApiToken != null && !internalApiToken.isBlank()) {
            builder.defaultHeader("X-Internal-Token", internalApiToken.trim());
        }
        return builder.build();
    }
}
