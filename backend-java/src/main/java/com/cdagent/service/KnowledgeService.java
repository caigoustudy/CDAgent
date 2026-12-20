package com.cdagent.service;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.cdagent.dto.CreateKbRequest;
import com.cdagent.dto.UploadDocumentRequest;
import com.cdagent.entity.KnowledgeBase;
import com.cdagent.entity.KnowledgeDocument;
import com.cdagent.mapper.KnowledgeBaseMapper;
import com.cdagent.mapper.KnowledgeDocumentMapper;
import java.time.LocalDateTime;
import java.util.List;
import java.util.Map;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Service;
import org.springframework.web.reactive.function.client.WebClient;

@Service
public class KnowledgeService {

    private static final Logger log = LoggerFactory.getLogger(KnowledgeService.class);

    private final KnowledgeBaseMapper kbMapper;
    private final KnowledgeDocumentMapper docMapper;
    private final WebClient pythonWebClient;

    public KnowledgeService(
            KnowledgeBaseMapper kbMapper,
            KnowledgeDocumentMapper docMapper,
            WebClient pythonEngineWebClient) {
        this.kbMapper = kbMapper;
        this.docMapper = docMapper;
        this.pythonWebClient = pythonEngineWebClient;
    }

    public List<KnowledgeBase> listKnowledgeBases() {
        return kbMapper.selectList(
                new LambdaQueryWrapper<KnowledgeBase>().orderByAsc(KnowledgeBase::getId));
    }

    public KnowledgeBase createKnowledgeBase(CreateKbRequest req) {
        KnowledgeBase kb = new KnowledgeBase();
        kb.setName(req.name());
        kb.setDomain(req.domain());
        kb.setDescription(req.description() != null ? req.description() : "");
        kb.setCreatedAt(LocalDateTime.now());
        kb.setUpdatedAt(LocalDateTime.now());
        kbMapper.insert(kb);
        return kb;
    }

    public List<KnowledgeDocument> listDocuments(Long kbId) {
        LambdaQueryWrapper<KnowledgeDocument> wrapper = new LambdaQueryWrapper<>();
        if (kbId != null) {
            wrapper.eq(KnowledgeDocument::getKbId, kbId);
        }
        wrapper.orderByDesc(KnowledgeDocument::getId);
        return docMapper.selectList(wrapper);
    }

    public KnowledgeDocument uploadAndIndexDocument(UploadDocumentRequest req) {
        KnowledgeBase kb = kbMapper.selectById(req.kbId());
        if (kb == null) {
            throw new IllegalArgumentException("知识库不存在: " + req.kbId());
        }

        KnowledgeDocument doc = new KnowledgeDocument();
        doc.setKbId(req.kbId());
        doc.setTitle(req.title());
        doc.setDocType(req.docType() != null && !req.docType().isBlank() ? req.docType() : "markdown");
        doc.setStatus("INDEXING");
        doc.setChunkCount(0);
        doc.setCreatedAt(LocalDateTime.now());
        doc.setUpdatedAt(LocalDateTime.now());
        docMapper.insert(doc);

        try {
            Map<String, Object> body = Map.of(
                    "docId", doc.getId(),
                    "kbId", doc.getKbId(),
                    "domain", kb.getDomain(),
                    "title", doc.getTitle(),
                    "content", req.content()
            );
            Map<String, Object> resp = pythonWebClient.post()
                    .uri("/internal/rag/ingest")
                    .contentType(MediaType.APPLICATION_JSON)
                    .bodyValue(body)
                    .retrieve()
                    .bodyToMono(new ParameterizedTypeReference<Map<String, Object>>() {})
                    .block();

            int chunkCount = resp != null && resp.get("chunkCount") instanceof Number n ? n.intValue() : 0;
            doc.setStatus("READY");
            doc.setChunkCount(chunkCount);
            doc.setErrorMsg(null);
        } catch (Exception ex) {
            log.error("触发 Python 知识库切片入库失败", ex);
            doc.setStatus("FAILED");
            doc.setErrorMsg(ex.getMessage());
        }
        doc.setUpdatedAt(LocalDateTime.now());
        docMapper.updateById(doc);
        return doc;
    }

    public void deleteDocument(Long docId) {
        docMapper.deleteById(docId);
        try {
            pythonWebClient.delete()
                    .uri("/internal/rag/document/{docId}", docId)
                    .retrieve()
                    .toBodilessEntity()
                    .block();
        } catch (Exception ex) {
            log.warn("删除 Milvus 向量切片失败 (docId={}): {}", docId, ex.getMessage());
        }
    }
}
