package com.cdagent.controller;

import com.cdagent.common.ApiResponse;
import com.cdagent.dto.CreateInterviewQuestionRequest;
import com.cdagent.dto.UpdateInterviewQuestionRequest;
import com.cdagent.entity.InterviewQuestion;
import com.cdagent.service.InterviewService;
import jakarta.validation.Valid;
import java.util.List;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/v1/interview/questions")
public class InterviewController {

    private final InterviewService interviewService;

    public InterviewController(InterviewService interviewService) {
        this.interviewService = interviewService;
    }

    @GetMapping
    public ApiResponse<List<InterviewQuestion>> listQuestions(
            @RequestParam(required = false) String category,
            @RequestParam(required = false) String difficulty,
            @RequestParam(required = false) String masteryStatus,
            @RequestParam(required = false) String keyword) {
        return ApiResponse.ok(
                interviewService.listQuestions(category, difficulty, masteryStatus, keyword));
    }

    @PostMapping("/generate")
    public ApiResponse<InterviewQuestion> generateAndSave(
            @Valid @RequestBody CreateInterviewQuestionRequest request) {
        return ApiResponse.ok(interviewService.generateAndSave(request));
    }

    @PostMapping("/{id}/regenerate")
    public ApiResponse<InterviewQuestion> regenerate(@PathVariable Long id) {
        return ApiResponse.ok(interviewService.regenerate(id));
    }

    @PutMapping("/{id}")
    public ApiResponse<InterviewQuestion> updateQuestion(
            @PathVariable Long id,
            @RequestBody UpdateInterviewQuestionRequest request) {
        return ApiResponse.ok(interviewService.updateQuestion(id, request));
    }

    @DeleteMapping("/{id}")
    public ApiResponse<Boolean> deleteQuestion(@PathVariable Long id) {
        interviewService.deleteQuestion(id);
        return ApiResponse.ok(true);
    }
}
