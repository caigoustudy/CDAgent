package com.cdagent.service;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.cdagent.dto.ChatStreamRequest;
import com.cdagent.entity.Conversation;
import com.cdagent.entity.Message;
import com.cdagent.mapper.ConversationMapper;
import com.cdagent.mapper.MessageMapper;
import com.cdagent.security.SensitiveDataMasker;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.CopyOnWriteArrayList;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.MediaType;
import org.springframework.http.codec.ServerSentEvent;
import org.springframework.stereotype.Service;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.servlet.mvc.method.annotation.SseEmitter;

@Service
public class ChatProxyService {

    private static final Logger log = LoggerFactory.getLogger(ChatProxyService.class);

    private final ConversationMapper conversationMapper;
    private final MessageMapper messageMapper;
    private final WebClient pythonWebClient;
    private final ObjectMapper objectMapper;

    public ChatProxyService(
            ConversationMapper conversationMapper,
            MessageMapper messageMapper,
            WebClient pythonEngineWebClient,
            ObjectMapper objectMapper) {
        this.conversationMapper = conversationMapper;
        this.messageMapper = messageMapper;
        this.pythonWebClient = pythonEngineWebClient;
        this.objectMapper = objectMapper;
    }

    public SseEmitter streamChat(ChatStreamRequest req) {
        SseEmitter emitter = new SseEmitter(5 * 60 * 1000L);

        Long convId = ensureConversation(req);
        String safeAttachment = SensitiveDataMasker.mask(req.attachmentText());
        saveUserMessage(convId, req, safeAttachment);

        // 读取最近 6 条历史消息传给 Python 编排引擎
        List<Message> recent = messageMapper.selectList(
                new LambdaQueryWrapper<Message>()
                        .eq(Message::getConversationId, convId)
                        .orderByDesc(Message::getId)
                        .last("LIMIT 6")
        );
        List<Map<String, String>> history = new ArrayList<>();
        for (int i = recent.size() - 1; i >= 0; i--) {
            Message m = recent.get(i);
            history.add(Map.of("role", m.getRole(), "content", m.getContent()));
        }

        Map<String, Object> payload = new HashMap<>();
        payload.put("conversationId", convId);
        payload.put("message", req.message());
        payload.put("kbIds", req.kbIds() != null ? req.kbIds() : List.of());
        payload.put("attachmentText", safeAttachment != null ? safeAttachment : "");
        payload.put("attachmentType", req.attachmentType() != null ? req.attachmentType() : "none");
        payload.put("history", history);

        sendEventQuietly(emitter, "meta", Map.of("conversationId", convId));

        StringBuilder answerBuilder = new StringBuilder();
        List<Map<String, Object>> traceEvents = new CopyOnWriteArrayList<>();

        pythonWebClient.post()
                .uri("/internal/agent/chat/stream")
                .contentType(MediaType.APPLICATION_JSON)
                .accept(MediaType.TEXT_EVENT_STREAM)
                .bodyValue(payload)
                .retrieve()
                .bodyToFlux(new ParameterizedTypeReference<ServerSentEvent<String>>() {})
                .subscribe(
                        sse -> handlePythonEvent(emitter, sse, answerBuilder, traceEvents),
                        err -> {
                            log.error("调用 Python AI 引擎流式接口失败", err);
                            sendEventQuietly(emitter, "error", Map.of(
                                    "code", "PYTHON_ENGINE_UNAVAILABLE",
                                    "message", "AI 编排引擎暂不可达：" + err.getMessage()
                            ));
                            emitter.complete();
                        },
                        () -> {
                            saveAssistantMessage(convId, answerBuilder.toString(), traceEvents);
                            emitter.complete();
                        }
                );

        return emitter;
    }

    private void handlePythonEvent(
            SseEmitter emitter,
            ServerSentEvent<String> sse,
            StringBuilder answerBuilder,
            List<Map<String, Object>> traceEvents) {
        String eventName = sse.event() != null ? sse.event() : "message";
        String rawData = sse.data() != null ? sse.data() : "{}";
        try {
            if ("token".equals(eventName)) {
                JsonNode node = objectMapper.readTree(rawData);
                answerBuilder.append(node.path("content").asText(""));
            } else if (!"meta".equals(eventName)) {
                traceEvents.add(Map.of(
                        "event", eventName,
                        "data", objectMapper.readValue(rawData, Object.class)
                ));
            }
            emitter.send(SseEmitter.event().name(eventName).data(rawData));
        } catch (IOException ex) {
            log.warn("SSE 客户端已断开连接: {}", ex.getMessage());
        }
    }

    private Long ensureConversation(ChatStreamRequest req) {
        if (req.conversationId() != null) {
            Conversation existing = conversationMapper.selectById(req.conversationId());
            if (existing != null) {
                existing.setUpdatedAt(LocalDateTime.now());
                conversationMapper.updateById(existing);
                return existing.getId();
            }
        }
        Conversation conv = new Conversation();
        String msg = req.message().trim();
        conv.setTitle(msg.length() > 30 ? msg.substring(0, 30) + "..." : msg);
        conv.setCreatedAt(LocalDateTime.now());
        conv.setUpdatedAt(LocalDateTime.now());
        conversationMapper.insert(conv);
        return conv.getId();
    }

    private void saveUserMessage(Long convId, ChatStreamRequest req, String safeAttachment) {
        Message msg = new Message();
        msg.setConversationId(convId);
        msg.setRole("user");
        msg.setContent(req.message());
        msg.setAttachmentType(req.attachmentType());
        msg.setAttachmentText(safeAttachment);
        msg.setCreatedAt(LocalDateTime.now());
        messageMapper.insert(msg);
    }

    private void saveAssistantMessage(Long convId, String content, List<Map<String, Object>> traceEvents) {
        if (content.isBlank()) {
            return;
        }
        try {
            Message msg = new Message();
            msg.setConversationId(convId);
            msg.setRole("assistant");
            msg.setContent(content);
            msg.setTraceJson(objectMapper.writeValueAsString(traceEvents));
            msg.setCreatedAt(LocalDateTime.now());
            messageMapper.insert(msg);
        } catch (Exception ex) {
            log.error("保存助手消息与轨迹失败", ex);
        }
    }

    private void sendEventQuietly(SseEmitter emitter, String name, Object data) {
        try {
            emitter.send(SseEmitter.event()
                    .name(name)
                    .data(objectMapper.writeValueAsString(data)));
        } catch (IOException ignored) {
            // 客户端断开时忽略
        }
    }
}
