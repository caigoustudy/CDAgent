package com.cdagent.service;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.cdagent.dto.CreateInterviewQuestionRequest;
import com.cdagent.dto.UpdateInterviewQuestionRequest;
import com.cdagent.entity.InterviewQuestion;
import com.cdagent.mapper.InterviewQuestionMapper;
import java.time.LocalDateTime;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Service;
import org.springframework.web.reactive.function.client.WebClient;

@Service
public class InterviewService {

    private static final Logger log = LoggerFactory.getLogger(InterviewService.class);

    private final InterviewQuestionMapper questionMapper;
    private final WebClient pythonWebClient;

    public InterviewService(
            InterviewQuestionMapper questionMapper,
            WebClient pythonEngineWebClient) {
        this.questionMapper = questionMapper;
        this.pythonWebClient = pythonEngineWebClient;
    }

    public List<InterviewQuestion> listQuestions(
            String category,
            String difficulty,
            String masteryStatus,
            String keyword) {
        LambdaQueryWrapper<InterviewQuestion> wrapper = new LambdaQueryWrapper<>();
        if (category != null && !category.isBlank()) {
            wrapper.eq(InterviewQuestion::getCategory, category.trim());
        }
        if (difficulty != null && !difficulty.isBlank()) {
            wrapper.eq(InterviewQuestion::getDifficulty, difficulty.trim());
        }
        if (masteryStatus != null && !masteryStatus.isBlank()) {
            wrapper.eq(InterviewQuestion::getMasteryStatus, masteryStatus.trim());
        }
        if (keyword != null && !keyword.isBlank()) {
            String kw = keyword.trim();
            wrapper.and(w -> w.like(InterviewQuestion::getQuestion, kw)
                    .or()
                    .like(InterviewQuestion::getTags, kw));
        }
        wrapper.orderByDesc(InterviewQuestion::getUpdatedAt)
                .orderByDesc(InterviewQuestion::getId);
        return questionMapper.selectList(wrapper);
    }

    public InterviewQuestion generateAndSave(CreateInterviewQuestionRequest req) {
        String normalizedQuestion = req.question().trim();
        InterviewQuestion existing = questionMapper.selectOne(
                new LambdaQueryWrapper<InterviewQuestion>()
                        .eq(InterviewQuestion::getQuestion, normalizedQuestion)
                        .last("LIMIT 1"));
        if (existing != null) {
            throw new IllegalArgumentException(
                    "该面试题已收录（ID=" + existing.getId() + "），如需刷新答案请直接点击「重新 AI 生成」");
        }

        Map<String, Object> aiResult = callPythonGenerate(
                normalizedQuestion,
                req.category(),
                req.difficulty());

        LocalDateTime now = LocalDateTime.now();
        InterviewQuestion entity = new InterviewQuestion();
        entity.setQuestion(asString(aiResult.get("question"), req.question().trim()));
        entity.setCategory(asString(aiResult.get("category"),
                req.category() != null && !req.category().isBlank() ? req.category().trim() : "general"));
        entity.setDifficulty(asString(aiResult.get("difficulty"),
                req.difficulty() != null && !req.difficulty().isBlank() ? req.difficulty().trim() : "medium"));
        entity.setTags(joinTags(aiResult.get("tags")));
        entity.setDetailedAnalysis(asString(aiResult.get("detailedAnalysis"), ""));
        entity.setReciteAnswer(asString(aiResult.get("reciteAnswer"), ""));
        entity.setMasteryStatus("TODO");
        entity.setCreatedAt(now);
        entity.setUpdatedAt(now);

        questionMapper.insert(entity);
        return entity;
    }

    public InterviewQuestion regenerate(Long id) {
        InterviewQuestion entity = questionMapper.selectById(id);
        if (entity == null) {
            throw new IllegalArgumentException("面试题不存在: " + id);
        }

        Map<String, Object> aiResult = callPythonGenerate(
                entity.getQuestion(),
                entity.getCategory(),
                entity.getDifficulty());

        entity.setQuestion(asString(aiResult.get("question"), entity.getQuestion()));
        entity.setCategory(asString(aiResult.get("category"), entity.getCategory()));
        entity.setDifficulty(asString(aiResult.get("difficulty"), entity.getDifficulty()));
        String regeneratedTags = joinTags(aiResult.get("tags"));
        if (!regeneratedTags.isBlank()) {
            entity.setTags(regeneratedTags);
        }
        entity.setDetailedAnalysis(asString(aiResult.get("detailedAnalysis"), entity.getDetailedAnalysis()));
        entity.setReciteAnswer(asString(aiResult.get("reciteAnswer"), entity.getReciteAnswer()));
        entity.setUpdatedAt(LocalDateTime.now());

        questionMapper.updateById(entity);
        return entity;
    }

    public InterviewQuestion updateQuestion(Long id, UpdateInterviewQuestionRequest req) {
        InterviewQuestion entity = questionMapper.selectById(id);
        if (entity == null) {
            throw new IllegalArgumentException("面试题不存在: " + id);
        }

        if (req.question() != null && !req.question().isBlank()) {
            entity.setQuestion(req.question().trim());
        }
        if (req.category() != null && !req.category().isBlank()) {
            entity.setCategory(req.category().trim());
        }
        if (req.difficulty() != null && !req.difficulty().isBlank()) {
            entity.setDifficulty(req.difficulty().trim());
        }
        if (req.tags() != null) {
            entity.setTags(req.tags().trim());
        }
        if (req.detailedAnalysis() != null) {
            entity.setDetailedAnalysis(req.detailedAnalysis());
        }
        if (req.reciteAnswer() != null) {
            entity.setReciteAnswer(req.reciteAnswer());
        }
        if (req.masteryStatus() != null && !req.masteryStatus().isBlank()) {
            entity.setMasteryStatus(req.masteryStatus().trim());
        }
        entity.setUpdatedAt(LocalDateTime.now());

        questionMapper.updateById(entity);
        return entity;
    }

    public void deleteQuestion(Long id) {
        questionMapper.deleteById(id);
    }

    private Map<String, Object> callPythonGenerate(String question, String category, String difficulty) {
        Map<String, Object> payload = new HashMap<>();
        payload.put("question", question);
        if (category != null && !category.isBlank()) {
            payload.put("category", category.trim());
        }
        if (difficulty != null && !difficulty.isBlank()) {
            payload.put("difficulty", difficulty.trim());
        }

        try {
            Map<String, Object> resp = pythonWebClient.post()
                    .uri("/internal/interview/generate")
                    .contentType(MediaType.APPLICATION_JSON)
                    .bodyValue(payload)
                    .retrieve()
                    .bodyToMono(new ParameterizedTypeReference<Map<String, Object>>() {})
                    .block();
            if (resp == null) {
                throw new IllegalStateException("Python AI 引擎返回为空");
            }
            return resp;
        } catch (Exception ex) {
            log.error("调用 Python 面试题解析服务失败", ex);
            throw new IllegalStateException("AI 解析面试题失败: " + ex.getMessage(), ex);
        }
    }

    private String asString(Object value, String fallback) {
        if (value == null) {
            return fallback;
        }
        String text = String.valueOf(value).trim();
        return text.isEmpty() ? fallback : text;
    }

    private String joinTags(Object rawTags) {
        if (rawTags instanceof List<?> list) {
            return list.stream()
                    .map(String::valueOf)
                    .map(String::trim)
                    .filter(s -> !s.isEmpty())
                    .distinct()
                    .collect(Collectors.joining(","));
        }
        if (rawTags instanceof String str) {
            return str.trim();
        }
        return "";
    }
}
