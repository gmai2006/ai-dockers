package com.example.demo;

import java.util.Map;
import java.util.stream.Collectors;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class MeController {

    @GetMapping("/api/me")
    @PreAuthorize("hasAuthority('SCOPE_access_as_user')")
    public Map<String, Object> me(@AuthenticationPrincipal Jwt jwt, Authentication auth) {
        return Map.of(
            "username", jwt.getClaimAsString("preferred_username"),
            "audience", jwt.getAudience(),
            "authorities", auth.getAuthorities().stream()
                .map(GrantedAuthority::getAuthority)
                .collect(Collectors.toList())
        );
    }

    @GetMapping("/api/engineering/projects")
    @PreAuthorize("hasRole('ENGINEERING')")
    public Map<String, String> engineeringOnly() {
        return Map.of("status", "Access granted to Engineering group member");
    }
}
