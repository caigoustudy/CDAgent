package com.cdagent.controller;

import com.cdagent.common.ApiResponse;
import com.cdagent.dto.CreateKbRequest;
import com.cdagent.dto.UploadDocumentRequest;
import com.cdagent.entity.KnowledgeBase;
import com.cdagent.entity.KnowledgeDocument;
import com.cdagent.service.KnowledgeService;
import jakarta.validation.Valid;
import java.util.List;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/v1/knowledge")
public class KnowledgeController {

    private final KnowledgeService knowledgeService;

    public KnowledgeController(KnowledgeService knowledgeService) {
        this.knowledgeService = knowledgeService;
    }

    @GetMapping("/bases")
    public ApiResponse<List<KnowledgeBase>> listBases() {
        return ApiResponse.ok(knowledgeService.listKnowledgeBases());
    }

    @PostMapping("/bases")
    public ApiResponse<KnowledgeBase> createBase(@Valid @RequestBody CreateKbRequest request) {
        return ApiResponse.ok(knowledgeService.createKnowledgeBase(request));
    }

    @GetMapping("/documents")
    public ApiResponse<List<KnowledgeDocument>> listDocuments(
            @RequestParam(required = false) Long kbId) {
        return ApiResponse.ok(knowledgeService.listDocuments(kbId));
    }

    @PostMapping("/documents")
    public ApiResponse<KnowledgeDocument> uploadDocument(
            @Valid @RequestBody UploadDocumentRequest request) {
        return ApiResponse.ok(knowledgeService.uploadAndIndexDocument(request));
    }

    @DeleteMapping("/documents/{id}")
    public ApiResponse<Boolean> deleteDocument(@PathVariable Long id) {
        knowledgeService.deleteDocument(id);
        return ApiResponse.ok(true);
    }
}
